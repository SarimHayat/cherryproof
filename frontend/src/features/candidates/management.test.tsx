import { screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { CandidateJob } from "@/features/applications/api";
import type { Comparison } from "@/features/matching/api";
import type { ResumeDetail } from "@/features/resumes/api";
import { emptyList, failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Candidate, CandidateSummary } from "./api";
import { readFilters, toAddress, toQuery } from "./filters";
import { today } from "./format";

const person = (id: string, name: string): CandidateSummary => ({
  id,
  full_name: name,
  location: null,
  latest_title: "Analyst",
  latest_company: null,
  skills: ["SQL"],
  total_months: 30,
  total_is_approximate: false,
  created_at: "2026-12-23T00:00:00Z",
});
const people = [person("c1", "Priya Nair"), person("c2", "Grace Bello"), person("c3", "Tomas H")];
const page = (items = people, changes = {}) =>
  Response.json({ items, total: items.length, unknown_experience: 0, ...changes });
const jobs = [
  { id: "j1", title: "Data Analyst", status: "open", required_skills: [], created_at: "" },
  { id: "j2", title: "Nurse", status: "closed", required_skills: [], created_at: "" },
];
const base = {
  "POST /auth/refresh": () => session(),
  "GET /candidates": () => page(),
  "GET /candidates/skills": () => Response.json([{ name: "SQL", candidates: 3 }]),
  "GET /jobs": () => Response.json({ items: jobs, total: 2 }),
};
const select = (name: string) => screen.findByRole("checkbox", { name: `Select ${name}` });

describe("finding candidates", () => {
  it("keeps every filter in the address and sends it to the API", () => {
    const address = new URLSearchParams("q=ana&skill=SQL&skill=C%2B%2B&experience=2-5&job=j1");
    const filters = readFilters(address);
    expect(toAddress(filters).toString()).toBe(address.toString());
    expect(toQuery(filters)).toBe(
      "min_years=2&under_years=5&q=ana&skill=SQL&skill=C%2B%2B&job_id=j1",
    );
    expect(readFilters(new URLSearchParams("experience=toString")).experience).toBe("");
  });

  it("filters by text, skill, experience and job, and can clear them", async () => {
    const calls = fakeApi(base);
    const { user, router } = open("/candidates");
    await user.type(await screen.findByLabelText("Search"), " priya {Enter}");
    await screen.findByText("3 candidates fit these filters.");
    await screen.findByRole("option", { name: "SQL (3)" });
    expect(
      within(screen.getByLabelText("Experience")).getAllByRole("option").at(-1),
    ).toHaveTextContent("10 years or more");
    await user.selectOptions(screen.getByLabelText("Skills"), "SQL");
    await user.selectOptions(screen.getByLabelText("Experience"), "10 years or more");
    await user.selectOptions(screen.getByLabelText("Applied for"), "Nurse (closed)");
    const wanted = "&min_years=10&q=priya&skill=SQL&job_id=j2";
    await waitFor(() => expect(calls.at(-1)?.query).toContain(wanted));
    await user.click(screen.getByRole("button", { name: "Remove SQL" }));
    await waitFor(() => expect(calls.at(-1)?.query).not.toContain("SQL"));
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(router.state.location.search).toBe("");
    expect(screen.getByLabelText("Search")).toHaveValue("");
  });

  it("goes from the search button in the menu straight to the search field", async () => {
    fakeApi(base);
    const { user, router } = open("/settings");
    await user.click(await screen.findByRole("link", { name: "Search candidates" }));
    expect(router.state.location.pathname).toBe("/candidates");
    expect(await screen.findByRole("searchbox")).toHaveFocus();
  });

  it("says who was left out because their experience is unknown", async () => {
    fakeApi({ ...base, "GET /candidates": () => page([], { unknown_experience: 2 }) });
    open("/candidates?experience=0-2");
    expect(await screen.findByText(/No candidates fit/)).toHaveTextContent(
      "2 more are left out because no job dates were found.",
    );
    expect(screen.getByRole("button", { name: "Clear filters" })).toBeVisible();
  });

  it("starts at page one again when a filter changes", async () => {
    fakeApi({ ...base, "GET /candidates": () => page(people, { total: 60 }) });
    const { user } = open("/candidates?page=2");
    expect(await screen.findByText("Page 2 of 3")).toBeVisible();
    await user.selectOptions(screen.getByLabelText("Experience"), "2 to 5 years");
    expect(await screen.findByText("Page 1 of 3")).toBeVisible();
  });
});

describe("chosen candidates", () => {
  it("can be compared, two to four at a time", async () => {
    fakeApi(base);
    const { user, router } = open("/candidates");
    await user.click(await select("Priya Nair"));
    expect(screen.getByRole("button", { name: "Compare" })).toBeDisabled();
    await user.click(await select("Tomas H"));
    await user.click(screen.getByRole("button", { name: "Compare" }));
    expect(router.state.location.pathname + router.state.location.search).toBe(
      "/compare?candidate=c1&candidate=c3",
    );
  });

  it("can be added to a job with the date they applied", async () => {
    const calls = fakeApi({
      ...base,
      "POST /jobs/j1/applicants": () => Response.json({ added: 2, already_there: 1 }),
    });
    const { user } = open("/candidates");
    await user.click(await screen.findByLabelText("Select everyone on this page"));
    await user.click(screen.getByRole("button", { name: "Add to a job" }));
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByLabelText("Date they applied")).toHaveValue(today());
    await user.selectOptions(dialog.getByLabelText("Job they applied for"), "Data Analyst");
    await user.click(dialog.getByRole("button", { name: "Add to job" }));
    expect(await screen.findByText("Added 2 to Data Analyst. 1 had already applied.")).toBeVisible();
    expect(calls.find((call) => call.endpoint.endsWith("/applicants"))?.body).toEqual({
      candidate_ids: ["c1", "c2", "c3"],
      applied_on: today(),
    });
    expect(screen.queryByText(/selected/)).not.toBeInTheDocument();
  });

  it("shows why adding failed and keeps the choice", async () => {
    fakeApi({ ...base, "POST /jobs/j1/applicants": () => failure(404, "A candidate was deleted.") });
    const { user } = open("/candidates");
    await user.click(await select("Priya Nair"));
    await user.click(screen.getByRole("button", { name: "Add to a job" }));
    await user.selectOptions(await screen.findByLabelText("Job they applied for"), "Data Analyst");
    await user.click(screen.getByRole("button", { name: "Add to job" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A candidate was deleted.");
    expect(await select("Priya Nair")).toBeChecked();
  });

  it("offers to add a job when there are none", async () => {
    fakeApi({ ...base, "GET /jobs": emptyList });
    const { user } = open("/candidates");
    await user.click(await select("Priya Nair"));
    await user.click(screen.getByRole("button", { name: "Add to a job" }));
    expect(await screen.findByRole("link", { name: "Add a job" })).toBeVisible();
  });
});

const profile: Candidate = {
  id: "c1",
  full_name: "Priya Nair",
  email: null,
  phone: null,
  location: null,
  summary: null,
  field_evidence: {},
  skills: [],
  education: [],
  work_experience: [],
  total_months: 0,
  total_is_approximate: false,
  resumes: [],
  same_email: [],
  created_at: "2026-12-23T00:00:00Z",
};

describe("the jobs of a candidate", () => {
  const past = (id: string, score: number) => ({
    id,
    score,
    confidence: "high" as const,
    created_at: "2026-12-20T10:00:00Z",
  });
  const history: CandidateJob[] = [
    {
      job_id: "j1",
      job_title: "Data Analyst",
      job_status: "open",
      applied_on: "2026-11-02",
      decision: "shortlist",
      stage: "contacted",
      is_outdated: true,
      scores: [past("m2", 0.8), past("m1", 0.6)],
    },
    {
      job_id: "j2",
      job_title: "Nurse",
      job_status: "draft",
      applied_on: null,
      decision: null,
      stage: null,
      is_outdated: false,
      scores: [],
    },
  ];
  const shown = {
    ...base,
    "GET /candidates/c1": () => Response.json(profile),
    "GET /candidates/c1/matches": () => Response.json(history),
  };

  it("shows applications, the newest score and earlier ones", async () => {
    fakeApi(shown);
    open("/candidates/c1");
    expect(await screen.findByText("Applied on 2 Nov 2026")).toBeVisible();
    expect(screen.getByRole("link", { name: "80% relevant" })).toHaveAttribute("href", "/matches/m2");
    expect(screen.getByText(/out of date/)).toBeVisible();
    expect(screen.getByText("Shortlist").closest("h3")).toHaveTextContent("Data Analyst");
    expect(screen.getByText("1 earlier score")).toBeVisible();
    expect(screen.getByText("No score, because this job is still a draft.")).toBeVisible();
  });

  it("leads to their place on the hiring board, and names it before deleting them", async () => {
    fakeApi(shown);
    const { user } = open("/candidates/c1");
    expect(await screen.findByRole("link", { name: "Contacted" })).toHaveAttribute(
      "href",
      "/jobs/j1/hiring?person=c1",
    );
    await user.click(screen.getByRole("button", { name: "Delete" }));
    expect(screen.getByRole("dialog")).toHaveTextContent(/leave the hiring board of Data Analyst,/);
  });

  it("can undo an application", async () => {
    let applied = true;
    fakeApi({
      ...shown,
      "GET /candidates/c1/matches": () =>
        Response.json(applied ? history : [{ ...history[0], applied_on: null }]),
      "DELETE /jobs/j1/applicants/c1": () => {
        applied = false;
        return new Response(null, { status: 204 });
      },
    });
    const { user } = open("/candidates/c1");
    await user.click(await screen.findByRole("button", { name: "Remove from Data Analyst" }));
    expect(await screen.findByText("Did not apply")).toBeVisible();
  });
});

describe("comparing", () => {
  const compared = (id: string, name: string, found: string | null, score: number) => ({
    id,
    full_name: name,
    latest_title: "Analyst",
    total_months: 24,
    total_is_approximate: false,
    degrees: ["BSc, Statistics"],
    match: {
      id: `m-${id}`,
      job_id: "j1",
      job_title: "Data Analyst",
      candidate_id: id,
      candidate_name: name,
      latest_title: "Analyst",
      decision: null,
      score,
      components: [
        { name: "skills" as const, score, weight: 0.6 },
        { name: "semantic" as const, score: 0.5, weight: 0.4 },
        { name: "experience" as const, score: null, weight: 0 },
        { name: "tfidf" as const, score: 0.1, weight: 0 },
      ],
      confidence: "high" as const,
      confidence_reasons: [],
      weights: { skills: 60, semantic: 40, experience: 0, tfidf: 0 },
      skills: {
        checks: [
          { requirement: "SQL", importance: "required" as const, found: "SQL", evidence: "SQL" },
          { requirement: "Python or R", importance: "required" as const, found, evidence: found && "Wrote Python" },
        ],
      },
      semantic: { pairs: [] },
      experience: { checks: [] },
      tfidf: { terms: [] },
      degrees: [],
      is_newest: true,
      is_outdated: false,
      created_at: "2026-12-23T00:00:00Z",
    },
  });
  const comparison: Comparison = {
    job_id: "j1",
    job_title: "Data Analyst",
    job_status: "open",
    candidates: [
      compared("c1", "Priya Nair", "Python", 1),
      compared("c2", "Grace Bello", null, 0.5),
      compared("c3", "Tomas H", null, 0.5),
    ],
  };
  const address = "/compare?job=j1&candidate=c1&candidate=c2&candidate=c3";
  const shown = { ...base, "GET /jobs/j1/comparison": () => Response.json(comparison) };
  const row = (name: string | RegExp) =>
    within(screen.getByRole("rowheader", { name }).closest("tr")!)
      .getAllByRole("cell")
      .map((cell) => cell.textContent);

  it("puts everyone next to each requirement", async () => {
    const calls = fakeApi(shown);
    open(address);
    expect(await screen.findByRole("columnheader", { name: /Priya Nair/ })).toBeVisible();
    expect(calls.map((call) => call.query)).toContain(
      "candidate=c1&candidate=c2&candidate=c3",
    );
    expect(row("Python or R")).toEqual([
      "Found PythonWrote Python",
      "Not found in the resume",
      "Not found in the resume",
    ]);
    expect(row(/^Skills/)).toEqual(["100%", "50%", "50%"]);
    // Parts that do not count towards the score are left out.
    expect(screen.queryByText("Shared words")).not.toBeInTheDocument();
    expect(screen.queryByText("Relevant experience")).not.toBeInTheDocument();
  });

  it("can show only what differs, and leave someone out", async () => {
    fakeApi(shown);
    const { user, router } = open(address);
    await user.click(await screen.findByLabelText("Show only what differs"));
    expect(screen.getByRole("rowheader", { name: "Python or R" })).toBeVisible();
    for (const same of ["SQL", "Degrees"]) {
      expect(screen.queryByRole("rowheader", { name: same })).not.toBeInTheDocument();
    }
    await user.click(screen.getByRole("link", { name: "Remove Tomas H from the comparison" }));
    expect(router.state.location.search).toBe("?job=j1&candidate=c1&candidate=c2");
  });

  it("does not compare old scores, and offers to update them", async () => {
    let scored = false;
    const old = {
      ...comparison,
      candidates: comparison.candidates.map((item, index) => (index ? { ...item, match: null } : item)),
    };
    fakeApi({
      ...shown,
      "GET /jobs/j1/comparison": () => Response.json(scored ? comparison : old),
      "POST /jobs/j1/matches": () => {
        scored = true;
        return Response.json({ items: [], total: 0 });
      },
    });
    const { user } = open(address);
    expect(await screen.findByText(/No up-to-date score/)).toHaveTextContent("Grace Bello, Tomas H");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Update scores" }));
    expect(await screen.findByRole("table")).toBeVisible();
  });

  it("asks for a job first when none was chosen", async () => {
    fakeApi(shown);
    const { user } = open("/compare?candidate=c1&candidate=c2");
    await screen.findByRole("option", { name: "Data Analyst" });
    await user.selectOptions(screen.getByLabelText("Job"), "Data Analyst");
    expect(await screen.findByRole("table")).toBeVisible();
  });

  it("explains an address that cannot be compared", async () => {
    fakeApi({ ...shown, "GET /jobs/j1/comparison": () => failure(404, "Candidate not found.") });
    open(address);
    expect(await screen.findByRole("alert")).toHaveTextContent("Candidate not found.");
  });

  it("says what to do when nobody was chosen", async () => {
    fakeApi(base);
    open("/compare");
    expect(await screen.findByText(/Select two to four candidates/)).toBeVisible();
  });
});

describe("the resume preview", () => {
  const resume: ResumeDetail = {
    id: "r1",
    candidate_id: "c1",
    original_filename: "Priya CV.pdf",
    content_type: "application/pdf",
    size_bytes: 10,
    status: "processed",
    error_code: null,
    error_message: null,
    page_count: 2,
    used_ocr: true,
    created_at: "2026-12-23T00:00:00Z",
    extracted_text: "Priya Nair\nSenior Data Analyst",
  };
  const picture = () => new Response(new Blob(["png"]), { headers: { "Content-Type": "image/png" } });

  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => "blob:page");
    URL.revokeObjectURL = vi.fn();
  });

  it("shows each page next to the text that was read", async () => {
    fakeApi({
      ...base,
      "GET /resumes/r1": () => Response.json(resume),
      "GET /resumes/r1/pages/1": picture,
      "GET /resumes/r1/pages/2": picture,
    });
    const { user } = open("/resumes/r1");
    expect(await screen.findByAltText(/Page 1 of Priya CV.pdf/)).toHaveAttribute("src", "blob:page");
    expect(screen.getByText(/Senior Data Analyst/)).toBeVisible();
    expect(screen.getByText(/It comes from a scan/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByAltText(/Page 2 of/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });

  it("shows only the text of a Word file", async () => {
    const word = { ...resume, content_type: "application/msword", page_count: null };
    fakeApi({ ...base, "GET /resumes/r1": () => Response.json(word) });
    open("/resumes/r1");
    expect(await screen.findByText(/Word files are shown as text only/)).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Original" })).not.toBeInTheDocument();
  });

  it("says why there is no text or picture", async () => {
    const broken = { ...resume, extracted_text: null, error_message: "This file is damaged." };
    fakeApi({
      ...base,
      "GET /resumes/r1": () => Response.json(broken),
      "GET /resumes/r1/pages/1": () => failure(404, "The stored file is missing."),
    });
    open("/resumes/r1");
    expect(await screen.findByText("This file is damaged.")).toBeVisible();
    expect(await screen.findByText(/stored file is missing/)).toBeVisible();
  });
});
