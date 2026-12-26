import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { emptyList, failure, fakeApi, quiet, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { AgendaPerson } from "./api";
import { agenda, interviewTime, shortMoment } from "./stages";

/** That many days from today, at eleven in the morning. */
const at = (days: number, now = new Date()) => {
  const moment = new Date(now);
  moment.setDate(moment.getDate() + days);
  moment.setHours(11, 0, 0, 0);
  return moment.toISOString();
};
const person = (name: string, changes: Partial<AgendaPerson> = {}): AgendaPerson => ({
  candidate_id: name,
  candidate_name: name,
  latest_title: null,
  match_id: null,
  score: null,
  stage: "shortlisted",
  shortlisted_at: at(-9),
  since: at(-9),
  last_activity: at(-9),
  interview_at: null,
  latest_note: null,
  job_id: "j1",
  job_title: "Data Analyst",
  ...changes,
});
const interview = (name: string, days: number, changes: Partial<AgendaPerson> = {}) =>
  person(name, { stage: "interview", interview_at: at(days), ...changes });

const home = {
  "POST /auth/refresh": () => session(),
  "GET /candidates": emptyList,
  "GET /jobs": emptyList,
};
const withPeople = (...people: AgendaPerson[]) => ({
  ...home,
  "GET /agenda": () => Response.json({ people }),
});

describe("who needs attention", () => {
  const now = new Date(2026, 5, 10, 14, 0);
  const names = (people: AgendaPerson[]) => {
    const { interviews, followUps } = agenda(people, now);
    return [interviews, followUps].map((list) => list.map((one) => one.candidate_name));
  };
  const on = (name: string, days: number) => interview(name, 0, { interview_at: at(days, now) });
  const quietFor = (name: string, days: number) =>
    person(name, { last_activity: at(-days, now) });

  it("lists interviews up to seven days ahead, the first one first", () => {
    expect(names([on("Week", 7), on("Later", 8), on("Tomorrow", 1)])).toEqual([
      ["Tomorrow", "Week"],
      [],
    ]);
  });

  it("follows up after an interview, or after days without news, the longest first", () => {
    const today = on("Today", 0); // eleven o'clock has already been
    expect(names([today, quietFor("Six", 6), quietFor("Five", 5), quietFor("Nine", 9)])).toEqual([
      [],
      ["Nine", "Six", "Today"],
    ]);
  });

  it("calls the nearest days by their name", () => {
    expect(interviewTime(at(0, now), now)).toBe("today, 11:00");
    expect(interviewTime(at(1, now), now)).toBe("tomorrow, 11:00");
    expect(interviewTime(at(-1, now), now)).toBe("yesterday, 11:00");
    expect(interviewTime(at(2, now), now)).toBe(shortMoment(at(2, now)));
  });
});

describe("the dashboard", () => {
  it("lists people of every job, and leads to them on their board", async () => {
    fakeApi(
      withPeople(
        interview("Priya Nair", 1),
        interview("Omar Aziz", -1, { job_id: "j2", job_title: "Nurse" }),
        person("Grace Okafor", { stage: "contacted" }),
      ),
    );
    open("/");
    const interviews = await screen.findByRole("region", { name: "Interviews" });
    expect(within(interviews).getAllByRole("listitem")).toHaveLength(1);
    expect(interviews).toHaveTextContent("Data AnalystInterview tomorrow, 11:00");
    expect(within(interviews).getByRole("link", { name: "Priya Nair" })).toHaveAttribute(
      "href",
      "/jobs/j1/hiring?stage=interview&person=Priya Nair",
    );
    const followUps = screen.getByRole("region", { name: "Time to follow up" });
    const [grace, omar] = within(followUps).getAllByRole("listitem");
    expect(grace).toHaveTextContent("Grace OkaforContacted for Data AnalystWaiting 9 days");
    expect(omar).toHaveTextContent("Omar AzizInterview for NurseInterview was yesterday, 11:00");
  });

  it("starts with five people and shows the rest when asked", async () => {
    fakeApi(withPeople(...["A", "B", "C", "D", "E", "F", "G"].map((name) => person(name))));
    const { user } = open("/");
    const list = await screen.findByRole("region", { name: "Time to follow up" });
    expect(screen.queryByRole("region", { name: "Interviews" })).not.toBeInTheDocument();
    expect(within(list).getAllByRole("listitem")).toHaveLength(5);
    await user.click(screen.getByRole("button", { name: "Show 2 more" }));
    expect(within(list).getAllByRole("listitem")).toHaveLength(7);
    await user.click(screen.getByRole("button", { name: "Show fewer" }));
    expect(within(list).getAllByRole("listitem")).toHaveLength(5);
  });

  it("takes no space when nobody needs attention", async () => {
    fakeApi({ ...home, "GET /agenda": quiet });
    open("/");
    await screen.findByRole("heading", { name: "Add a job" });
    expect(screen.queryByRole("region", { name: "Time to follow up" })).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Interviews" })).not.toBeInTheDocument();
  });

  it("still shows the rest when the people cannot be loaded, and can try again", async () => {
    let works = false;
    fakeApi({
      ...home,
      "GET /agenda": () =>
        works ? Response.json({ people: [person("Priya Nair")] }) : failure(500, "Broken"),
    });
    const { user } = open("/");
    expect(await screen.findByText("Broken")).toBeVisible();
    expect(screen.getByRole("heading", { name: "Add a job" })).toBeVisible();
    works = true;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("link", { name: "Priya Nair" })).toBeVisible();
  });
});
