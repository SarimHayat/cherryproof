import { screen, within } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { emptyList, failure, fakeApi, quiet, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { MatchingOverview, Overview } from "./api";

const overview: Overview = {
  candidates: 12,
  jobs: { open: 1, draft: 1, closed: 0 },
  applications: 3,
  skills: [
    { name: "SQL", candidates: 7 },
    { name: "C++", candidates: 1 },
  ],
  experience: [
    { from_years: 0, to_years: 2, candidates: 1 },
    { from_years: 2, to_years: 5, candidates: 4 },
    { from_years: 5, to_years: 10, candidates: 5 },
    { from_years: 10, to_years: null, candidates: 0 },
  ],
  unknown_experience: 2,
  applicants_per_job: [
    { job_id: "j1", title: "Data Analyst", status: "open", applicants: 3 },
    { job_id: "j2", title: "Nurse", status: "draft", applicants: 0 },
  ],
  jobs_not_shown: 0,
  period: "week",
  trend: [
    { start: "2026-12-14", applications: 2 },
    { start: "2026-12-21", applications: 1 },
  ],
};
const none: Overview = {
  ...overview,
  candidates: 0,
  jobs: { open: 0, draft: 0, closed: 0 },
  applications: 0,
  skills: [],
  experience: overview.experience.map((band) => ({ ...band, candidates: 0 })),
  unknown_experience: 0,
  applicants_per_job: [],
  trend: [],
};
const matching: MatchingOverview = {
  scores: 4,
  outdated: 1,
  distribution: Array.from({ length: 10 }, (_, n) => ({
    from_percent: n * 10,
    to_percent: n === 9 ? 100 : n * 10 + 9,
    scores: n === 1 ? 3 : n === 7 ? 1 : 0,
  })),
  coverage: [
    { requirement: "dbt", found: 0, candidates: 4 },
    { requirement: "SQL", found: 1, candidates: 4 },
  ],
  requirements: 2,
};
const noScores = {
  ...matching,
  scores: 0,
  outdated: 0,
  coverage: [],
  requirements: 0,
  distribution: matching.distribution.map((band) => ({ ...band, scores: 0 })),
};
const nobody = { none: 0, shortlist: 0, maybe: 0, no: 0 };
const jobs = [
  {
    id: "j1",
    title: "Data Analyst",
    status: "open",
    required_skills: [],
    decisions: nobody,
    created_at: "",
  },
];
const shown = {
  "POST /auth/refresh": () => session(),
  "GET /jobs": () => Response.json({ items: jobs, total: 1 }),
  "GET /analytics": () => Response.json(overview),
  "GET /analytics/matching": () => Response.json(matching),
};
const card = async (name: string) =>
  within((await screen.findByRole("heading", { name })).closest("section")!);
/** Opens the table of a chart and returns its rows as text. */
async function table(name: string, user: ReturnType<typeof open>["user"]) {
  const chart = await card(name);
  await user.click(chart.getByRole("button", { name: `Table: ${name}` }));
  const rows = chart.getAllByRole("row").slice(1);
  return rows.map((row) => [...row.children].map((cell) => cell.textContent));
}

// Loading the chart library for the first time can take longer than a test waits.
beforeAll(() => import("@/pages/AnalyticsPage"), 30_000);

describe("the analytics page", () => {
  it("offers every chart as a table with the same numbers", async () => {
    fakeApi(shown);
    const { user } = open("/analytics");
    expect(await table("Applications over time", user)).toEqual([
      ["14 Dec", "2 applications"],
      ["21 Dec", "1 application"],
    ]);
    expect(await table("Most common skills", user)).toEqual([
      ["SQL", "7 candidates"],
      ["C++", "1 candidate"],
    ]);
    expect(await table("Applicants per job", user)).toEqual([
      ["Data Analyst", "3 applicants"],
      ["Nurse (draft)", "0 applicants"],
    ]);
    expect((await table("Years of experience", user)).map(([band]) => band)).toEqual([
      "Under 2",
      "2 to 5",
      "5 to 10",
      "10 or more",
    ]);
    expect(await table("Required skills your candidates have", user)).toEqual([
      ["dbt", "0 of 4 (0%)"],
      ["SQL", "1 of 4 (25%)"],
    ]);
    expect((await table("Matching scores", user))[1]).toEqual(["10–19%", "3 scores"]);
    expect(screen.getByText(/2 candidates not counted/)).toBeVisible();
    expect(screen.getByText(/1 of 4 scores is out of date/)).toBeVisible();
  });

  it("links numbers to the candidates behind them", async () => {
    fakeApi(shown);
    const { user } = open("/analytics");
    await table("Most common skills", user);
    await table("Years of experience", user);
    const address = (name: string) => screen.getByRole("link", { name }).getAttribute("href");
    expect(address("C++")).toBe("/candidates?skill=C%2B%2B");
    expect(address("10 or more")).toBe("/candidates?experience=10-");
    expect(address("2 to 5")).toBe("/candidates?experience=2-5");
  });

  it("can look at the scores of one job", async () => {
    const calls = fakeApi(shown);
    const { user } = open("/analytics");
    await screen.findByRole("option", { name: "Data Analyst" });
    await user.selectOptions(screen.getByLabelText("Job"), "Data Analyst");
    await screen.findByRole("heading", { name: "Matching scores" });
    expect(calls.map((call) => call.query)).toContain("job_id=j1");
  });

  it("shows no charts at all when there is nothing to count", async () => {
    fakeApi({ ...shown, "GET /analytics": () => Response.json(none) });
    open("/analytics");
    expect(await screen.findByText("Nothing to count yet")).toBeVisible();
    expect(screen.queryByRole("button", { name: /Table/ })).not.toBeInTheDocument();
  });

  it("explains each chart that has no data yet", async () => {
    fakeApi({
      ...shown,
      "GET /analytics": () => Response.json({ ...none, candidates: 1, unknown_experience: 1 }),
      "GET /analytics/matching": () => Response.json(noScores),
    });
    open("/analytics");
    expect(await screen.findByText(/No applications recorded yet/)).toBeVisible();
    expect(screen.getByText("No usable job dates were found in any profile.")).toBeVisible();
    expect(await screen.findByText("No scores yet. Open a job and match candidates.")).toBeVisible();
    expect(screen.getByText(/This needs scores/)).toBeVisible();
    expect(screen.queryByRole("button", { name: /Table/ })).not.toBeInTheDocument();
  });

  it("says when the numbers cannot be loaded", async () => {
    fakeApi({ ...shown, "GET /analytics": () => failure(500, "Broken") });
    open("/analytics");
    expect(await screen.findByRole("alert")).toBeVisible();
  });
});

describe("the dashboard", () => {
  const start = {
    ...shown,
    "GET /agenda": quiet,
    "GET /candidates": emptyList,
    "GET /jobs/j1/matches": () => Response.json({ items: [], total: 0, decisions: nobody }),
  };

  it("shows applications once there are some", async () => {
    fakeApi(start);
    open("/");
    expect(await screen.findByRole("heading", { name: "Applicants per job" })).toBeVisible();
    expect(screen.getByRole("link", { name: "See all analytics" })).toBeVisible();
  });

  it("does not show an empty chart", async () => {
    const calls = fakeApi({ ...start, "GET /analytics": () => Response.json(none) });
    open("/");
    await screen.findByRole("heading", { name: "Add some resumes" });
    expect(calls.some((call) => call.endpoint === "GET /analytics")).toBe(true);
    expect(screen.queryByRole("heading", { name: "Applications" })).not.toBeInTheDocument();
  });

  it("shows the scores and the review of the job someone picks", async () => {
    const nurse = { ...jobs[0], id: "j2", title: "Nurse", decisions: { ...nobody, none: 2 } };
    const calls = fakeApi({
      ...start,
      "GET /jobs": () => Response.json({ items: [...jobs, nurse], total: 2 }),
      "GET /jobs/j2/matches": () =>
        Response.json({ items: [], total: 0, decisions: { ...nobody, none: 2, shortlist: 1 } }),
    });
    const { user } = open("/");
    // It starts with the job where people still wait for a decision.
    const picker = await screen.findByRole("combobox", { name: "Job to show" });
    expect(picker).toHaveValue("j2");
    expect(await screen.findByText("1 of 3 reviewed")).toBeVisible();

    await user.selectOptions(picker, "Data Analyst");
    expect(await screen.findByText("Nobody has been compared with this job yet.")).toBeVisible();
    const asked = calls.filter((call) => call.endpoint === "GET /analytics/matching");
    expect(asked.at(-1)?.query).toContain("j1");
  });
});

it("opens and closes the menu on a phone", async () => {
  fakeApi({ ...shown, "GET /candidates": emptyList });
  const { user } = open("/candidates");
  const menu = await screen.findByRole("button", { name: "Menu" });
  expect(menu).toHaveAttribute("aria-expanded", "false");
  await user.click(menu);
  expect(menu).toHaveAttribute("aria-expanded", "true");
  await user.click(screen.getByRole("link", { name: "Jobs" }));
  expect(menu).toHaveAttribute("aria-expanded", "false");
});

it("closes the account menu with Escape or by leaving it, and keeps your place", async () => {
  fakeApi({ ...shown, "GET /candidates": emptyList });
  const { user } = open("/candidates");
  const account = await screen.findByRole("button", { name: "Your account" });
  await user.click(account);
  expect(screen.getByText("ana@example.com")).toBeVisible();
  await user.keyboard("{Escape}");
  expect(screen.queryByText("ana@example.com")).not.toBeInTheDocument();
  expect(account).toHaveFocus();

  await user.keyboard("{Enter}");
  screen.getByRole("button", { name: "Sign out" }).focus();
  await user.tab();
  expect(screen.queryByText("ana@example.com")).not.toBeInTheDocument();
});

it("explains a page that breaks, instead of going blank", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  fakeApi({ ...shown, "GET /analytics": () => Response.json({ candidates: 1 }) });
  open("/analytics");
  expect(await screen.findByRole("heading", { name: "This page could not be shown" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Reload" })).toBeVisible();
  vi.restoreAllMocks();
});
