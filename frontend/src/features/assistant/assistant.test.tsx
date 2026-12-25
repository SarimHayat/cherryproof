import { screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Answer, Turn } from "./api";
import { nextQuestions } from "./next";

const nothing: Answer = {
  intent: "unknown",
  text: "I did not understand that.",
  notes: [],
  records: [],
  choices: [],
  candidate_ids: [],
  read_by_model: false,
};
const found: Answer = {
  ...nothing,
  intent: "find",
  text: "1 candidate with SQL.",
  notes: ["I did not use these words: “juggling”."],
  records: [
    {
      title: "Priya Nair",
      detail: "Data Analyst, Contoso. 5 years worked",
      facts: [
        { text: "SQL", quote: "- Wrote SQL queries", found: true },
        { text: "dbt", found: false },
      ],
      candidate_id: "c1",
      match_id: "m1",
    },
  ],
  search: { q: "", skills: ["C++"], job_id: null },
  job_id: "j1",
  candidate_ids: ["c1"],
};

function start(...answers: (Answer | Response)[]) {
  const calls = fakeApi({
    "POST /auth/refresh": () => session(),
    "GET /candidates/skills": () =>
      Response.json([
        { name: "dbt", candidates: 1 },
        { name: "SQL", candidates: 3 },
        { name: "Excel", candidates: 5 },
      ]),
    "GET /jobs": () =>
      Response.json({
        items: [
          { id: "j0", title: "Nurse", status: "closed", decisions: { none: 4 } },
          { id: "j1", title: "Data Analyst", status: "open", decisions: { none: 2 } },
        ],
        total: 2,
      }),
    "POST /assistant/query": () => {
      const next = answers.shift()!;
      return next instanceof Response ? next : Response.json(next);
    },
  });
  const asked = () => calls.filter((call) => call.endpoint === "POST /assistant/query");
  return { asked, ...open("/assistant") };
}

it("answers with records, quotes and links", async () => {
  const { user, asked } = start(found);
  await user.type(await screen.findByLabelText("Your question"), "  Who knows SQL? {Enter}");
  const log = within(screen.getByRole("log"));
  expect(await log.findByText("1 candidate with SQL.")).toBeInTheDocument();
  expect(log.getByRole("heading", { name: "You asked: Who knows SQL?" })).toBeInTheDocument();
  expect(log.getByRole("link", { name: "Priya Nair" })).toHaveAttribute("href", "/candidates/c1");
  expect(log.getByRole("link", { name: "See the score of Priya Nair" })).toHaveAttribute(
    "href",
    "/matches/m1",
  );
  expect(log.getByText("- Wrote SQL queries")).toBeInTheDocument();
  expect(log.getByText("dbt: not found")).toBeInTheDocument();
  expect(log.getByText(/juggling/)).toBeInTheDocument();
  expect(log.getByRole("link", { name: "Open in the candidate list" })).toHaveAttribute(
    "href",
    "/candidates?skill=C%2B%2B",
  );
  expect(asked()[0]!.body).toEqual({
    question: "Who knows SQL?",
    job_id: null,
    candidate_ids: [],
  });
  expect(screen.getByLabelText("Your question")).toHaveValue("");
});

it("starts from a ready question about the recruiter's own jobs, and sends along what the conversation is about", async () => {
  const { user, asked } = start(found, nothing);
  await user.click(
    await screen.findByRole("button", { name: "Find people Who knows Excel and SQL?" }),
  );
  await screen.findByText("1 candidate with SQL.");
  expect(asked()[0]!.body).toMatchObject({ question: "Who knows Excel and SQL?" });
  expect(screen.queryByRole("button", { name: /^Best fit/ })).not.toBeInTheDocument();
  // The pressed button is gone, so the keyboard goes on from what it asked.
  expect(screen.getByRole("heading", { name: /^You asked/ }).closest("li")).toHaveFocus();
  await user.type(screen.getByLabelText("Your question"), "Compare them{Enter}");
  await screen.findByText("I did not understand that.");
  expect(asked()[1]!.body).toEqual({
    question: "Compare them",
    job_id: "j1",
    candidate_ids: ["c1"],
  });
});

it("asks the same question again with the chosen person", async () => {
  const unclear: Answer = {
    ...nothing,
    intent: "summarize",
    text: "Which one do you mean?",
    choices: [
      { label: "Sam Jones", detail: "Nurse", candidate_id: "s1" },
      { label: "Sam Carter", candidate_id: "s2" },
    ],
  };
  const { user, asked } = start(unclear, found);
  await user.type(await screen.findByLabelText("Your question"), "Tell me about Sam{Enter}");
  await user.click(await screen.findByRole("button", { name: "Sam Carter" }));
  await screen.findByText("1 candidate with SQL.");
  expect(asked()[1]!.body).toEqual({
    question: "Tell me about Sam",
    job_id: null,
    candidate_ids: ["s2"],
  });
});

it("sends only the chosen people, and remembers them for a second choice", async () => {
  const which = (id: string, label: string): Answer => ({
    ...nothing,
    text: `Which ${label}?`,
    choices: [{ label, candidate_id: id }],
  });
  const { user, asked } = start(
    { ...found, candidate_ids: ["c1", "c2"] },
    which("s1", "Sam"),
    which("m1", "Maria"),
    { ...nothing, text: "Which job?", choices: [{ label: "Nurse", job_id: "j9" }] },
    found,
  );
  const field = await screen.findByLabelText("Your question");
  await user.type(field, "First{Enter}");
  await screen.findByText("1 candidate with SQL.");
  await user.type(field, "Compare Sam and Maria{Enter}");
  await user.click(await screen.findByRole("button", { name: "Sam" }));
  await user.click(await screen.findByRole("button", { name: "Maria" }));
  await user.click(await screen.findByRole("button", { name: "Nurse" }));
  await waitFor(() => expect(asked()).toHaveLength(5));
  const about = asked().map((call) => {
    const { job_id: job, candidate_ids: people } = call.body as Record<string, unknown>;
    return [job, people];
  });
  expect(about).toEqual([
    [null, []],
    ["j1", ["c1", "c2"]],
    ["j1", ["s1"]],
    ["j1", ["s1", "m1"]],
    ["j9", ["s1", "m1"]],
  ]);
});

it("links a comparison and a ranking to their pages", async () => {
  const compare: Answer = { ...found, intent: "compare", candidate_ids: ["c1", "c2"] };
  const { user } = start(compare, { ...found, intent: "rank" });
  const field = await screen.findByLabelText("Your question");
  await user.type(field, "Compare{Enter}");
  expect(await screen.findByRole("link", { name: "Open the full comparison" })).toHaveAttribute(
    "href",
    "/compare?job=j1&candidate=c1&candidate=c2",
  );
  await user.type(field, "Best{Enter}");
  expect(await screen.findByRole("link", { name: "Open the ranking" })).toHaveAttribute(
    "href",
    "/jobs/j1/matches",
  );
});

it("leads a question about interviews to where the answer is", async () => {
  const { user } = start({
    ...nothing,
    intent: "hiring",
    text: "I cannot see the hiring board.",
    job_id: "j1",
  });
  await user.type(await screen.findByRole("textbox"), "Who has an interview?{Enter}");
  expect(await screen.findByRole("link", { name: "Open the dashboard" })).toHaveAttribute(
    "href",
    "/",
  );
  expect(screen.getByRole("link", { name: "Open the hiring board" })).toHaveAttribute(
    "href",
    "/jobs/j1/hiring",
  );
});

it("says when a language model helped", async () => {
  const { user } = start({ ...found, read_by_model: true });
  await user.type(await screen.findByLabelText("Your question"), "Hm{Enter}");
  expect(await screen.findByText(/Your language model helped/)).toBeInTheDocument();
});

it("offers to ask again after a failure", async () => {
  const { user, asked } = start(failure(500, "Something went wrong."), found);
  await user.type(await screen.findByLabelText("Your question"), "Who knows SQL?{Enter}");
  expect(await screen.findByRole("alert")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Ask again" }));
  await screen.findByText("1 candidate with SQL.");
  expect(asked()).toHaveLength(2);
});

it("keeps the conversation while looking at another page, until it is started again", async () => {
  const { user, router } = start(found);
  await user.type(await screen.findByLabelText("Your question"), "Who knows SQL?{Enter}");
  await screen.findByText("1 candidate with SQL.");
  await router.navigate("/somewhere-else");
  await waitFor(() => expect(screen.queryByRole("log")).not.toBeInTheDocument());
  await router.navigate("/assistant");
  expect(await screen.findByText("1 candidate with SQL.")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Start again" }));
  expect(screen.queryByText("1 candidate with SQL.")).not.toBeInTheDocument();
  expect(
    await screen.findByRole("button", { name: "Best fit Who fits best for Data Analyst?" }),
  ).toBeInTheDocument();
  expect(screen.getByLabelText("Your question")).toHaveFocus();
});

it("does not send an empty question", async () => {
  const { user, asked } = start();
  await user.type(await screen.findByLabelText("Your question"), "   {Enter}");
  expect(asked()).toHaveLength(0);
});

it("suggests what to ask next, and asks it with one press", async () => {
  const { user, asked } = start(found, nothing);
  await user.type(await screen.findByLabelText("Your question"), "Who knows SQL?{Enter}");
  await user.click(await screen.findByRole("button", { name: "Summarize Priya Nair" }));
  await waitFor(() => expect(asked()).toHaveLength(2));
  expect(asked()[1]!.body).toEqual({
    question: "Summarize Priya Nair",
    job_id: "j1",
    candidate_ids: ["c1"],
  });
});

it("suggests only what fits the answer and was not asked before", () => {
  const turn = (question: string, answer?: Partial<Answer>): Turn => ({
    id: 1,
    question,
    about: { job_id: null, candidate_ids: [] },
    chosen: [],
    answer: answer && { ...nothing, ...answer },
  });
  const known = { skills: ["Excel", "SQL"], job: "Nurse" };
  const several = { ...found, candidate_ids: ["c1", "c2"] };
  expect(nextQuestions([turn("Who?", { ...several, job_id: null })], known)[0]).toBe(
    "Compare them for Nurse",
  );
  expect(nextQuestions([turn("Who knows Excel?", several)], known)).toEqual([
    "Compare them",
    "Which of them know SQL?",
    "Summarize Priya Nair",
  ]);
  expect(
    nextQuestions([turn("compare them", several), turn("Who knows Excel?", several)], known),
  ).not.toContain("Compare them");
  expect(nextQuestions([turn("Hm", {})], known)[0]).toBe("Who fits best for Nurse?");
  // While it asks who is meant, or has no answer, there is nothing to go on from.
  expect(nextQuestions([turn("Sam?", { choices: [{ label: "Sam" }] })], known)).toEqual([]);
  expect(nextQuestions([turn("Who?")], known)).toEqual([]);
  expect(nextQuestions([], known)).toEqual([]);
});
