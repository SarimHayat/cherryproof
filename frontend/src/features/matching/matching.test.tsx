import { cleanup, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { failure, fakeApi, quiet, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Decision, MatchDetail, MatchList, MatchSummary } from "./api";
import { levelsFor } from "./Standing";

const weights = { skills: 40, semantic: 35, experience: 25, tfidf: 0 };
const job = {
  id: "j1",
  title: "Data Analyst",
  description: "SQL",
  status: "open",
  requirements: [],
  requirements_outdated: false,
  left_out: [],
  applicants: 0,
  created_at: "2026-12-23T00:00:00Z",
};
const components: MatchSummary["components"] = [
  { name: "skills", score: 0.5, weight: 0.4 },
  { name: "semantic", score: 0.6, weight: 0.35 },
  { name: "experience", score: 0.4, weight: 0.25 },
  { name: "tfidf", score: 0.2, weight: 0 },
];
const priya: MatchSummary = {
  id: "m1",
  candidate_id: "c1",
  candidate_name: "Priya Nair",
  latest_title: "Senior Data Analyst",
  score: 0.66,
  components,
  confidence: "medium",
  required_skills: 2,
  required_skills_found: 1,
  applied: false,
  decision: null,
  is_outdated: false,
};
const detail: MatchDetail = {
  id: "m1",
  job_id: "j1",
  job_title: "Data Analyst",
  candidate_id: "c1",
  candidate_name: "Priya Nair",
  latest_title: "Senior Data Analyst",
  decision: null,
  score: 0.66,
  components,
  confidence: "medium",
  confidence_reasons: ["approximate_dates"],
  weights,
  skills: {
    checks: [
      { requirement: "SQL or MySQL", importance: "required", found: "SQL", evidence: "Wrote SQL reports" },
      { requirement: "Python", importance: "required", found: null, evidence: null },
      { requirement: "dbt", importance: "preferred", found: "dbt", evidence: null },
    ],
  },
  semantic: {
    pairs: [{ requirement: "Build dashboards", resume: "Designed reports", similarity: 0.62 }],
  },
  experience: {
    checks: [
      {
        requirement: "3+ years of SQL",
        importance: "required",
        needed_years: 3,
        relevant_years: 2.5,
        roles: [
          { title: "Analyst", company: "Contoso", months: 24, counts: 1, reason: "skill", match: "SQL" },
          { title: "Reporter", company: null, months: 12, counts: 0.5, reason: "related_job_title", match: "Data Analyst" },
          { title: "Barista", company: "Cafe", months: null, counts: 0, reason: "unrelated", match: null },
        ],
      },
    ],
    years_score: 0.8,
    skills_score: 0.5,
  },
  tfidf: { terms: [{ term: "dashboards", share: 1 }] },
  degrees: [],
  is_newest: true,
  is_outdated: false,
  created_at: "2026-12-23T00:00:00Z",
};

const list = (changes: Partial<MatchList> = {}) => () =>
  Response.json({
    items: [priya],
    total: 1,
    candidates: 1,
    applicants: 0,
    decisions: { none: 1, shortlist: 0, maybe: 0, no: 0 },
    to_score: 0,
    weights,
    ...changes,
  });
const nobody = { items: [], total: 0, decisions: { none: 0, shortlist: 0, maybe: 0, no: 0 } };
const shown = {
  "POST /auth/refresh": () => session(),
  "GET /jobs/j1": () => Response.json(job),
  "GET /jobs/j1/matches": list(),
  "GET /matches/m1": () => Response.json(detail),
  "GET /settings/scoring": () => Response.json({ weights, defaults: weights }),
};
const section = (name: string) =>
  within(screen.getByRole("heading", { name }).closest("section")!);

describe("the picture of where everyone stands", () => {
  it("stacks people whose scores are close, and gives distant ones the same level", () => {
    expect(levelsFor([0.8, 0.5, 0.49, 0.48, 0.1], 0.05)).toEqual([0, 0, 1, 2, 0]);
  });

  it("uses the emptiest level when all of them are full", () => {
    const levels = levelsFor([0.106, 0.105, 0.104, 0.103, 0.102, 0.101, 0.1], 0.05);
    expect(levels).toEqual([0, 1, 2, 3, 4, 5, 0]);
  });

  it("opens the person you click", async () => {
    const omar = { ...priya, id: "m2", candidate_id: "c2", candidate_name: "Omar Haddad", score: 0.3 };
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": list({ items: [priya, omar], total: 2 }),
      "GET /matches/m2": () => Response.json({ ...detail, id: "m2", candidate_name: "Omar Haddad" }),
    });
    const { user, router } = open("/jobs/j1/matches");
    await user.click(await screen.findByTitle("Omar Haddad, 30%"));
    expect(await screen.findByRole("heading", { name: "Omar Haddad" })).toBeVisible();
    expect(router.state.location.search).toContain("person=m2");
  });
});

describe("the dashboard", () => {
  const jobs = [
    {
      id: "j1",
      title: "Data Analyst",
      status: "open",
      required_skills: [],
      decisions: { none: 1, shortlist: 2, maybe: 0, no: 1 },
      created_at: "",
    },
    {
      id: "j2",
      title: "Nurse",
      status: "draft",
      required_skills: [],
      decisions: nobody.decisions,
      created_at: "",
    },
  ];
  const home = {
    ...shown,
    "GET /agenda": quiet,
    "GET /jobs": () => Response.json({ items: jobs, total: 2 }),
    "GET /candidates": () => Response.json({ items: [], total: 1, unknown_experience: 0 }),
    "GET /analytics": () => Response.json({ applications: 0 }),
    "GET /analytics/matching": () =>
      Response.json({ scores: 0, outdated: 0, distribution: [], coverage: [], requirements: 0 }),
  };

  it("starts with the people who wait for a decision, for open jobs only", async () => {
    fakeApi({
      ...home,
      "GET /jobs/j1/matches": list({ decisions: { none: 1, shortlist: 2, maybe: 0, no: 1 }, total: 4 }),
    });
    open("/");
    const review = await screen.findByRole("link", { name: "Review 1 person" });
    expect(review).toHaveAttribute("href", "/jobs/j1/matches?list=none");
    expect(screen.getByText("2 on the shortlist, 0 maybe, 1 no")).toBeVisible();
    expect(screen.getByRole("link", { name: "Data Analyst" })).toBeVisible();
    expect(screen.queryByText("Nurse")).not.toBeInTheDocument();
    expect(screen.getByText("3 of 4 reviewed")).toBeVisible();
    const total = (label: string) => screen.getByText(label).closest("li")!;
    expect(total("Waiting for your decision")).toHaveTextContent(/^1 /);
    expect(total("On a shortlist")).toHaveTextContent(/^2 /);
    expect(total("Open jobs")).toHaveTextContent(/^1 /);
  });

  it("says so when nobody was compared, or when the numbers cannot be loaded", async () => {
    let works = true;
    fakeApi({
      ...home,
      "GET /jobs/j1/matches": () => (works ? list(nobody)() : failure(500, "It did not work.")),
    });
    open("/");
    expect(await screen.findByText("Nobody has been compared with this job yet.")).toBeVisible();
    expect(screen.getByRole("link", { name: "Match candidates" })).toHaveAttribute("href", "/jobs/j1/matches");
    works = false;
    cleanup();
    open("/");
    expect(await screen.findByText("It did not work.")).toBeVisible();
  });
});

describe("the ranking", () => {
  it("shows each score, and the evidence of the first person next to it", async () => {
    fakeApi(shown);
    open("/jobs/j1/matches");
    const row = within((await screen.findByRole("link", { name: "Priya Nair" })).closest("tr")!);
    expect(row.getByText("66%")).toBeVisible();
    expect(row.getByText("1 of 2")).toBeVisible();
    const person = within(screen.getByRole("complementary", { name: "Chosen person" }));
    expect(await person.findByRole("heading", { name: "Priya Nair" })).toBeVisible();
    const asked = (name: string) => person.getByText(name).closest("li")!;
    expect(within(asked("SQL or MySQL")).getByRole("img", { name: "Found" })).toBeVisible();
    expect(asked("SQL or MySQL")).toHaveTextContent("Wrote SQL reports");
    expect(within(asked("Python")).getByRole("img", { name: "Not found" })).toBeVisible();
    expect(within(asked("3+ years of SQL")).getByRole("img", { name: "Partly" })).toBeVisible();
    expect(person.getByText("Relevant experience").parentElement).toHaveTextContent("40%");
    expect(person.queryByText(/Shared words/)).not.toBeInTheDocument();
    expect(person.getByText(/not a hiring recommendation/)).toBeVisible();
    expect(screen.queryByRole("button", { name: /Match|Update/ })).not.toBeInTheDocument();
  });

  it("says who applied only while others did not", async () => {
    const applied = { ...priya, applied: true };
    const some = { items: [applied], candidates: 2, applicants: 1 };
    fakeApi({ ...shown, "GET /jobs/j1/matches": list(some) });
    open("/jobs/j1/matches");
    expect(await screen.findByText("Senior Data Analyst, applied")).toBeVisible();
    cleanup();
    fakeApi({ ...shown, "GET /jobs/j1/matches": list({ ...some, candidates: 1 }) });
    open("/jobs/j1/matches");
    expect(await screen.findByRole("link", { name: "Priya Nair" })).toBeVisible();
    expect(screen.queryByText(/, applied/)).not.toBeInTheDocument();
  });

  it("scores candidates and then shows the result", async () => {
    let scored = false;
    const calls = fakeApi({
      ...shown,
      "GET /jobs/j1/matches": () =>
        scored ? list()() : list({ ...nobody, to_score: 1 })(),
      "POST /jobs/j1/matches": () => {
        scored = true;
        return list()();
      },
    });
    const { user } = open("/jobs/j1/matches");
    expect(await screen.findByText(/1 candidate ready/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Match candidates" }));
    expect(await screen.findByRole("link", { name: "Priya Nair" })).toBeVisible();
    expect(calls.filter((call) => call.endpoint === "POST /jobs/j1/matches")).toHaveLength(1);
  });

  it("marks old scores and offers to update them", async () => {
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": list({ items: [{ ...priya, is_outdated: true }], to_score: 1 }),
    });
    open("/jobs/j1/matches");
    expect(await screen.findByText("Out of date")).toBeVisible();
    expect(screen.getByRole("button", { name: "Update scores" })).toBeVisible();
  });

  it("explains why matching failed and lets the recruiter try again", async () => {
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": list({ ...nobody, to_score: 1 }),
      "POST /jobs/j1/matches": () => failure(409, "This job has nothing to measure."),
    });
    const { user } = open("/jobs/j1/matches");
    await user.click(await screen.findByRole("button", { name: "Match candidates" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("nothing to measure");
    expect(screen.getByRole("button", { name: "Match candidates" })).toBeEnabled();
  });

  it.each([
    ["draft", {}, "Check requirements", "/jobs/j1"],
    ["closed", {}, "See job", "/jobs/j1"],
    ["open", { candidates: 0, to_score: 0 }, "Upload resumes", "/resumes"],
  ])("a %s job without scores says what to do first", async (status, changes, name, href) => {
    fakeApi({
      ...shown,
      "GET /jobs/j1": () => Response.json({ ...job, status }),
      "GET /jobs/j1/matches": list({ ...nobody, to_score: 1, ...changes }),
    });
    open("/jobs/j1/matches");
    const links = await screen.findAllByRole("link", { name });
    expect(links.at(-1)).toHaveAttribute("href", href);
    expect(screen.queryByRole("button", { name: "Match candidates" })).not.toBeInTheDocument();
  });

  it("saves a decision, shows it everywhere and takes it back", async () => {
    let decision: Decision | null = null;
    const calls = fakeApi({
      ...shown,
      "GET /jobs/j1/matches": () =>
        list({
          items: [{ ...priya, decision }],
          decisions: { ...nobody.decisions, [decision ?? "none"]: 1 },
        })(),
      "GET /matches/m1": () => Response.json({ ...detail, decision }),
      "PUT /jobs/j1/decisions/c1": (init) => {
        decision = JSON.parse(init.body as string).decision;
        return new Response(null, { status: 204 });
      },
    });
    const { user, router } = open("/jobs/j1/matches");
    const button = await screen.findByRole("button", { name: "Shortlist" });
    expect(button).toHaveAttribute("aria-pressed", "false");
    await user.click(button);
    expect(await screen.findByRole("link", { name: "Shortlist 1" })).toBeVisible();
    expect(button).toHaveAttribute("aria-pressed", "true");
    const row = screen.getByRole("link", { name: "Priya Nair" }).closest("tr")!;
    expect(row).toHaveTextContent("Shortlist");
    expect(router.state.location.search).toBe("?person=m1");
    await user.click(button);
    expect(await screen.findByRole("link", { name: "To review 1" })).toBeVisible();
    expect(calls.filter((call) => call.endpoint.startsWith("PUT")).map((call) => call.body)).toEqual(
      [{ decision: "shortlist" }, { decision: null }],
    );
  });

  it("draws the check mark for someone who was just shortlisted, and ends the review", async () => {
    let decision: Decision | null = null;
    const decided = { ...priya, id: "m1" };
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": (_init, query) => {
        const items = query.get("decision") === (decision ?? "none") ? [{ ...decided, decision }] : [];
        const decisions = { ...nobody.decisions, [decision ?? "none"]: 1 };
        return list({ items, total: items.length, decisions })();
      },
      "GET /matches/m1": () => Response.json({ ...detail, decision }),
      "PUT /jobs/j1/decisions/c1": (init) => {
        decision = JSON.parse(init.body as string).decision;
        return new Response(null, { status: 204 });
      },
    });
    const { user } = open("/jobs/j1/matches?list=none");
    const button = await screen.findByRole("button", { name: "Shortlist" });
    expect(button.querySelector("svg")).toBeNull();
    await user.click(button);
    expect(await screen.findByText("Everyone is reviewed")).toBeVisible();
    expect(button.querySelector(".pen")).not.toBeNull();
    const faces = within(screen.getByRole("list", { name: "Shortlisted" }));
    expect((await faces.findByText("Priya Nair")).closest("li")).toHaveClass("land");
  });

  it("shows an earlier decision without drawing it", async () => {
    fakeApi({ ...shown, "GET /matches/m1": () => Response.json({ ...detail, decision: "shortlist" }) });
    open("/matches/m1");
    const button = await screen.findByRole("button", { name: "Shortlist" });
    expect(button.querySelector("svg")).not.toBeNull();
    expect(button.querySelector(".pen")).toBeNull();
  });

  it("fills the dial on the score page, and not in the ranking", async () => {
    fakeApi(shown);
    open("/matches/m1");
    await screen.findByRole("table");
    expect(document.querySelectorAll(".tick-on")).toHaveLength(14); // 66% of 21
    cleanup();
    open("/jobs/j1/matches");
    await screen.findByRole("heading", { name: "Where the score comes from" });
    expect(document.querySelector(".tick-on")).toBeNull();
  });

  it("says when someone leaves the hiring board, and can undo it", async () => {
    let decision: Decision | null = "shortlist";
    fakeApi({
      ...shown,
      "GET /matches/m1": () => Response.json({ ...detail, decision }),
      "PUT /jobs/j1/decisions/c1": (init) => {
        decision = JSON.parse(init.body as string).decision;
        return new Response(null, { status: 204 });
      },
    });
    const { user } = open("/jobs/j1/matches?person=m1");
    await user.click(await screen.findByRole("button", { name: "Maybe" }));
    expect(await screen.findByText(/left the hiring board. Their stage/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(decision).toBe("shortlist"));
    await waitFor(() =>
      expect(screen.queryByText(/left the hiring board. Their stage/)).not.toBeInTheDocument(),
    );
    expect(screen.getByRole("button", { name: "Shortlist" })).toHaveFocus();
  });

  it("brings the chosen person into view where the list scrolls by itself", async () => {
    // The browser of these tests has no layout, so the heights and the scrolling are made up here.
    const height = vi.spyOn(Element.prototype, "scrollHeight", "get").mockReturnValue(900);
    const seen: string[] = [];
    Element.prototype.scrollIntoView = function () {
      seen.push(this.id);
    };
    try {
      fakeApi(shown);
      open("/jobs/j1/matches?person=m1");
      await waitFor(() => expect(seen).toEqual(["person-m1"]));
    } finally {
      height.mockRestore();
      Reflect.deleteProperty(Element.prototype, "scrollIntoView");
    }
  });

  it("shows a degree the job asks for next to the degrees in the resume", async () => {
    const degree = {
      id: "r9",
      kind: "education",
      importance: "required",
      text: "BSc or similar",
      minimum_years: null,
      skills: [],
      evidence: null,
      confidence: "high",
      source: "extracted",
    };
    fakeApi({
      ...shown,
      "GET /jobs/j1": () => Response.json({ ...job, requirements: [degree] }),
      "GET /matches/m1": () => Response.json({ ...detail, degrees: ["MSc Statistics"] }),
    });
    open("/jobs/j1/matches");
    const line = (await screen.findByText("BSc or similar")).closest("li")!;
    expect(line).toHaveTextContent("The resume shows MSc Statistics.");
    expect(within(line).getByRole("img", { name: "Check this yourself" })).toBeVisible();
  });

  it("says why a decision was not saved", async () => {
    fakeApi({
      ...shown,
      "PUT /jobs/j1/decisions/c1": () => failure(404, "Candidate not found."),
    });
    const { user } = open("/jobs/j1/matches");
    await user.click(await screen.findByRole("button", { name: "Maybe" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Candidate not found.");
    expect(screen.getByRole("button", { name: "Maybe" })).toHaveAttribute("aria-pressed", "false");
  });

  it("shows one list, and searches it", async () => {
    const calls = fakeApi({
      ...shown,
      "GET /jobs/j1/matches": (_, query) => (query.has("q") ? list({ items: [], total: 0 }) : list())(),
    });
    const { user, router } = open("/jobs/j1/matches");
    await user.click(await screen.findByRole("link", { name: "To review 1" }));
    expect(screen.getByRole("link", { name: "To review 1" })).toHaveAttribute("aria-current", "true");
    await user.type(screen.getByRole("searchbox"), "grace{Enter}");
    expect(await screen.findByText("Nobody on this list fits your search.")).toBeVisible();
    expect(router.state.location.search).toBe("?list=none&q=grace");
    const { query } = calls.at(-1)!;
    expect(query).toContain("decision=none&q=grace");
    await user.clear(screen.getByRole("searchbox"));
    expect(await screen.findByRole("link", { name: "Priya Nair" })).toBeVisible();
  });

  it("opens another person from anywhere in their row", async () => {
    const grace = { ...priya, id: "m2", candidate_id: "c2", candidate_name: "Grace Okafor" };
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": list({ items: [priya, grace], total: 2 }),
      "GET /matches/m2": () =>
        Response.json({ ...detail, id: "m2", candidate_id: "c2", candidate_name: "Grace Okafor" }),
    });
    const { user } = open("/jobs/j1/matches");
    const link = await screen.findByRole("link", { name: "Grace Okafor" });
    await user.click(within(link.closest("tr")!).getByText("66%"));
    expect(await screen.findByRole("heading", { name: "Grace Okafor" })).toBeVisible();
    expect(link).toHaveAttribute("aria-current", "true");
    // Selecting someone to compare is a different thing, and does not open them.
    await user.click(screen.getByRole("checkbox", { name: "Select Priya Nair" }));
    expect(screen.getByRole("heading", { name: "Grace Okafor" })).toBeVisible();
    await user.click(screen.getByRole("link", { name: "Back to the list" }));
    expect(await screen.findByRole("heading", { name: "Priya Nair" })).toBeVisible();
  });

  it("goes to the next person, also after a decision took someone off the list", async () => {
    const person = (n: number, name: string) => ({
      ...priya,
      id: `m${n}`,
      candidate_id: `c${n}`,
      candidate_name: name,
    });
    let waiting = [person(1, "Priya Nair"), person(2, "Grace Okafor"), person(3, "Omar Haddad")];
    const one = (n: number, name: string) => () =>
      Response.json({ ...detail, id: `m${n}`, candidate_id: `c${n}`, candidate_name: name });
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": () => list({ items: waiting, total: waiting.length })(),
      "GET /matches/m2": one(2, "Grace Okafor"),
      "GET /matches/m3": one(3, "Omar Haddad"),
      "PUT /jobs/j1/decisions/c2": () => {
        waiting = waiting.filter((match) => match.id !== "m2");
        return new Response(null, { status: 204 });
      },
    });
    const { user } = open("/jobs/j1/matches?list=none");
    expect(await screen.findByText("1 of 3")).toBeVisible();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    const next = screen.getByRole("button", { name: "Next" });
    await user.click(next);
    expect(await screen.findByRole("heading", { name: "Grace Okafor" })).toBeVisible();
    expect(screen.getByText("2 of 3")).toBeVisible();

    await user.click(screen.getByRole("button", { name: "No" }));
    await waitFor(() => expect(screen.queryByText("2 of 3")).not.toBeInTheDocument());
    // Grace stays open until you move on, and nobody is skipped.
    expect(screen.getByRole("heading", { name: "Grace Okafor" })).toBeVisible();
    await user.click(next);
    expect(await screen.findByRole("heading", { name: "Omar Haddad" })).toBeVisible();
    expect(next).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByRole("heading", { name: "Priya Nair" })).toBeVisible();
  });

  describe("with the keyboard", () => {
    const grace = { ...priya, id: "m2", candidate_id: "c2", candidate_name: "Grace Okafor" };
    const two = () => {
      const saved: unknown[] = [];
      const decide = (init: RequestInit) => {
        saved.push(JSON.parse(init.body as string).decision);
        return new Response(null, { status: 204 });
      };
      fakeApi({
        ...shown,
        "GET /jobs/j1/matches": list({ items: [priya, grace], total: 2 }),
        "GET /matches/m2": () => Response.json({ ...detail, ...grace }),
        "PUT /jobs/j1/decisions/c1": decide,
        "PUT /jobs/j1/decisions/c2": decide,
      });
      return saved;
    };

    it("goes to the next person and decides, but not while typing", async () => {
      const saved = two();
      const { user } = open("/jobs/j1/matches");
      await screen.findByRole("heading", { name: "Priya Nair" });
      await user.keyboard("{ArrowRight}");
      expect(await screen.findByRole("heading", { name: "Grace Okafor" })).toBeVisible();
      expect(screen.getByText("Grace Okafor, 2 of 2")).toBeInTheDocument();
      await user.keyboard("m");
      await waitFor(() => expect(saved).toEqual(["maybe"]));
      await user.type(screen.getByRole("searchbox"), "sam{ArrowLeft}");
      expect(screen.getByRole("heading", { name: "Grace Okafor" })).toBeVisible();
      expect(saved).toEqual(["maybe"]);
    });

    it("can be turned off, and that is remembered", async () => {
      const saved = two();
      const { user } = open("/jobs/j1/matches");
      await user.click(await screen.findByRole("button", { name: "Turn off the keys" }));
      await user.keyboard("s{ArrowRight}");
      expect(screen.getByRole("heading", { name: "Priya Nair" })).toBeVisible();
      expect(saved).toEqual([]);
      expect(localStorage.getItem("review-keys")).toBe("off");
      await user.click(screen.getByRole("button", { name: "Turn on the keys" }));
      expect(localStorage.getItem("review-keys")).toBeNull();
    });
  });

  it("decides about several people at once", async () => {
    const grace = { ...priya, id: "m2", candidate_id: "c2", candidate_name: "Grace Okafor" };
    const calls = fakeApi({
      ...shown,
      "GET /jobs/j1/matches": list({ items: [priya, grace], total: 2 }),
      "PUT /jobs/j1/decisions": () => Response.json({ changed: 2, off_the_shortlist: 1 }),
    });
    const { user } = open("/jobs/j1/matches");
    await user.click(await screen.findByRole("checkbox", { name: "Select Priya Nair" }));
    await user.click(screen.getByRole("checkbox", { name: "Select Grace Okafor" }));
    const together = within(screen.getByRole("group", { name: "Decide about everyone selected" }));
    await user.click(together.getByRole("button", { name: "No" }));
    const result = await screen.findByText(/^No for 2 people. 1 person left the hiring board/);
    expect(result).toHaveFocus();
    expect(calls.find((call) => call.endpoint === "PUT /jobs/j1/decisions")?.body).toEqual({
      decision: "no",
      candidate_ids: ["c1", "c2"],
    });
    expect(screen.getByRole("checkbox", { name: "Select Priya Nair" })).not.toBeChecked();
  });

  it("says when everyone is reviewed, and leads to the hiring board", async () => {
    const decisions = { none: 0, shortlist: 3, maybe: 0, no: 5 };
    fakeApi({
      ...shown,
      "GET /jobs/j1/matches": (_init, query) =>
        query.get("decision") === "shortlist"
          ? list({ items: [priya], total: 3, decisions })()
          : list({ items: [], total: 0, decisions })(),
    });
    open("/jobs/j1/matches?list=none");
    expect(await screen.findByText("Everyone is reviewed")).toBeVisible();
    expect(screen.getByText("3 shortlisted, 5 no")).toBeVisible();
    const faces = within(screen.getByRole("list", { name: "Shortlisted" }));
    expect(await faces.findByText("Priya Nair")).toBeInTheDocument();
    // They were finished on an earlier visit, so nothing is drawn.
    expect(document.querySelector(".pen, .land")).toBeNull();
    expect(screen.getByRole("link", { name: "Open the hiring board" })).toHaveAttribute(
      "href",
      "/jobs/j1/hiring",
    );
  });

  it("can be opened from the job", async () => {
    fakeApi(shown);
    const { user } = open("/jobs/j1");
    await user.click(await screen.findByRole("link", { name: "Ranking" }));
    expect(await screen.findByRole("heading", { name: "Ranking for Data Analyst" })).toBeVisible();
  });
});

describe("one match", () => {
  it("shows how the total is made up", async () => {
    fakeApi(shown);
    open("/matches/m1");
    expect(await screen.findByRole("link", { name: "Jobs" })).toHaveAttribute("aria-current", "page");
    const row = (name: string) =>
      within(table.getByRole("rowheader", { name }).closest("tr")!)
        .getAllByRole("cell")
        .map((cell) => cell.textContent);
    const table = within(await screen.findByRole("table"));
    expect(row("Skills")).toEqual(["50%", "40%", "20.0"]);
    expect(row("Relevant experience")).toEqual(["40%", "25%", "10.0"]);
    // Shared words count for nothing here, so they are left out.
    expect(screen.queryByText("Shared words")).not.toBeInTheDocument();
    expect(screen.getByText("Some gaps")).toBeVisible();
    expect(screen.getByText(/gives only years/)).toBeVisible();
  });

  it("shows shared words once they count towards the score", async () => {
    const parts = components.map((part) =>
      part.name === "tfidf" ? { ...part, weight: 0.1 } : part,
    );
    fakeApi({
      ...shown,
      "GET /matches/m1": () => Response.json({ ...detail, components: parts }),
    });
    open("/matches/m1");
    expect(await screen.findByRole("rowheader", { name: "Shared words" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "Shared words" })).toBeVisible();
  });

  it("folds a long list of meanings", async () => {
    const pairs = ["A", "B", "C", "D", "E", "F"].map((letter) => ({
      requirement: `Asks for ${letter}`,
      resume: "Reports",
      similarity: 0.4,
    }));
    fakeApi({
      ...shown,
      "GET /matches/m1": () => Response.json({ ...detail, semantic: { pairs } }),
    });
    const { user } = open("/matches/m1");
    const button = await screen.findByRole("button", { name: "Show all 6" });
    expect(screen.getByText("Asks for D")).toBeVisible();
    expect(screen.queryByText("Asks for E")).not.toBeInTheDocument();
    await user.click(button);
    expect(screen.getByText("Asks for F")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Show fewer" }));
    expect(screen.queryByText("Asks for F")).not.toBeInTheDocument();
  });

  it("can be decided about here too", async () => {
    fakeApi({
      ...shown,
      "GET /matches/m1": () => Response.json({ ...detail, decision: "maybe" }),
    });
    open("/matches/m1");
    const group = await screen.findByRole("group", { name: "Your decision about Priya Nair" });
    expect(within(group).getByRole("button", { pressed: true })).toHaveTextContent("Maybe");
  });

  it("shows the evidence for skills, and which ones are missing", async () => {
    fakeApi(shown);
    open("/matches/m1");
    await screen.findByRole("table");
    const skills = section("Skills");
    expect(skills.getByText("Required: 1 of 2 found")).toBeVisible();
    expect(skills.getByText("Found SQL")).toBeVisible();
    expect(skills.getByText("Wrote SQL reports")).toBeVisible();
    expect(skills.getByText("Python").closest("li")).toHaveTextContent("Not found in the resume");
  });

  it("says which jobs counted as experience and why", async () => {
    fakeApi(shown);
    open("/matches/m1");
    await screen.findByRole("table");
    const experience = section("Relevant experience");
    expect(experience.getByText(/2.5 years relevant, 3 years asked/)).toBeVisible();
    const role = (name: string) => experience.getByText(name).closest("li");
    expect(role("Analyst, Contoso")).toHaveTextContent("2 yearsCounts in full. It shows SQL.");
    expect(role("Reporter")).toHaveTextContent("Counts for half");
    expect(role("Barista, Cafe")).toHaveTextContent("No usable datesDoes not count");
    expect(experience.getByText(/^The years cover/)).toHaveTextContent(
      "The years cover 80% of what is asked. The skills score is 50%, so they count for 40%.",
    );
  });

  it("does not mention skills where they did not hold the years back", async () => {
    // A job without skills, or a score from before this rule.
    const match = { ...detail, experience: { checks: detail.experience.checks } };
    fakeApi({ ...shown, "GET /matches/m1": () => Response.json(match) });
    open("/matches/m1");
    await screen.findByRole("table");
    expect(screen.queryByText(/^The years cover/)).not.toBeInTheDocument();
  });

  it("does not show a zero for a part the job cannot measure", async () => {
    const parts = components.map((part) =>
      part.name === "experience" ? { ...part, score: null, weight: 0 } : part,
    );
    const match = { ...detail, components: parts, experience: { checks: [] }, is_outdated: true };
    fakeApi({ ...shown, "GET /matches/m1": () => Response.json(match) });
    open("/matches/m1");
    const cell = await screen.findByRole("rowheader", { name: "Relevant experience" });
    expect(cell.closest("tr")).toHaveTextContent("None");
    expect(screen.getByText("This job does not ask for a number of years.")).toBeVisible();
    expect(screen.getByText(/Something has changed/)).toBeVisible();
  });

  it("says when a newer score exists", async () => {
    const old = { ...detail, is_newest: false, is_outdated: true };
    fakeApi({ ...shown, "GET /matches/m1": () => Response.json(old) });
    open("/matches/m1");
    expect(await screen.findByText(/earlier score, from 23 Dec 2026/)).toBeVisible();
    expect(screen.queryByText(/Something has changed/)).not.toBeInTheDocument();
  });

  it("explains a match that no longer exists", async () => {
    fakeApi({ ...shown, "GET /matches/m1": () => failure(404, "Match not found.") });
    open("/matches/m1");
    expect(await screen.findByRole("heading", { name: "Match not found" })).toBeVisible();
  });
});

describe("scoring weights", () => {
  const field = (name: string) => screen.getByLabelText(`${name} (%)`);

  it("only saves weights that add up to 100", async () => {
    const changed = { skills: 50, semantic: 25, experience: 25, tfidf: 0 };
    const calls = fakeApi({
      ...shown,
      "PUT /settings/scoring": () => Response.json({ weights: changed, defaults: weights }),
    });
    const { user } = open("/settings/scoring");
    const save = await screen.findByRole("button", { name: "Save weights" });
    await user.clear(field("Skills"));
    expect(screen.getByText("Enter a whole number for every part.")).toBeVisible();
    await user.type(field("Skills"), "50");
    expect(screen.getByText(/Total: 110%/)).toBeVisible();
    expect(save).toBeDisabled();
    await user.clear(field("Meaning"));
    await user.type(field("Meaning"), "25");
    expect(screen.getByText("Total: 100%")).toBeVisible();
    await user.click(save);
    expect(await screen.findByText(/Weights saved/)).toBeVisible();
    expect(calls.at(-1)?.body).toEqual(changed);
  });

  it("points out a value that is not a whole number", async () => {
    const calls = fakeApi(shown);
    const { user } = open("/settings/scoring");
    await user.type(await screen.findByLabelText("Skills (%)"), ".5");
    await user.click(screen.getByRole("button", { name: "Save weights" }));
    expect(await screen.findByText("Use a whole number from 0 to 100.")).toBeVisible();
    expect(field("Skills")).toBeInvalid();
    expect(calls.some((call) => call.endpoint.startsWith("PUT"))).toBe(false);
  });

  it("asks before leaving with weights that are not saved", async () => {
    fakeApi(shown);
    const { user, router } = open("/settings/scoring");
    await user.type(await screen.findByLabelText("Skills (%)"), "1");
    await user.click(screen.getByRole("link", { name: "Candidates" }));
    expect(await screen.findByRole("dialog", { name: "Leave without saving?" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/settings/scoring");
  });

  it("can go back to the defaults", async () => {
    const own = { skills: 100, semantic: 0, experience: 0, tfidf: 0 };
    fakeApi({
      ...shown,
      "GET /settings/scoring": () => Response.json({ weights: own, defaults: weights }),
    });
    const { user } = open("/settings/scoring");
    await user.click(await screen.findByRole("button", { name: "Fill in the defaults" }));
    expect(field("Skills")).toHaveValue("40");
    expect(field("Meaning")).toHaveValue("35");
  });
});
