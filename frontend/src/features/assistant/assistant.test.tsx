import { screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Answer } from "./api";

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

it("starts from an example, and sends along what the conversation is about", async () => {
  const { user, asked } = start(found, nothing);
  await user.click(
    await screen.findByRole("button", { name: "Find candidates with Python and SQL" }),
  );
  await screen.findByText("1 candidate with SQL.");
  expect(screen.queryByText("Try one of these")).not.toBeInTheDocument();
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
  expect(screen.getByText("Try one of these")).toBeInTheDocument();
});

it("does not send an empty question", async () => {
  const { user, asked } = start();
  await user.type(await screen.findByLabelText("Your question"), "   {Enter}");
  expect(asked()).toHaveLength(0);
});
