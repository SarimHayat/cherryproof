import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { emptyList, failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Job, Requirement } from "./api";
import { toForm, toRequirements } from "./requirementsForm";

const requirement = (changes: Partial<Requirement>): Requirement => ({
  id: "r0",
  kind: "skill",
  importance: "required",
  text: "SQL",
  skills: ["SQL"],
  minimum_years: null,
  evidence: "Strong SQL skills",
  confidence: "high",
  source: "extracted",
  ...changes,
});

const job: Job = {
  id: "j1",
  title: "Data Analyst",
  description: "Requirements\n- Strong SQL skills",
  status: "draft",
  requirements_outdated: false,
  left_out: [],
  applicants: 0,
  created_at: "2026-12-23T00:00:00Z",
  requirements: [
    requirement({ id: "r1" }),
    requirement({
      id: "r2",
      importance: "preferred",
      text: "Tableau or Looker",
      skills: ["Looker", "Tableau"],
      confidence: "low",
      evidence: "Experience with Tableau/Looker",
    }),
    requirement({
      id: "r3",
      kind: "experience",
      text: "3+ years in analysis",
      skills: ["SQL"],
      minimum_years: 3,
      evidence: "3+ years in analysis",
    }),
    requirement({ id: "r4", kind: "responsibility", text: "Build reports", skills: [] }),
  ],
};

const noDecisions = { none: 0, shortlist: 0, maybe: 0, no: 0 };
const signedIn = { "POST /auth/refresh": () => session() };
const shown = { ...signedIn, "GET /jobs/j1": () => Response.json(job) };
const section = (name: string) =>
  within(screen.getByRole("heading", { name }).closest("section")!);

describe("the job list", () => {
  it("says what to do when it is empty", async () => {
    fakeApi({ ...signedIn, "GET /jobs": emptyList });
    open("/jobs");
    expect(await screen.findByText("Add your first job")).toBeVisible();
    expect(screen.getByRole("link", { name: "Add a job" })).toHaveAttribute("href", "/jobs/new");
  });

  it("shows how far each review is, and starts it", async () => {
    const jobs = [
      { ...job, status: "open", decisions: { none: 9, shortlist: 2, maybe: 1, no: 0 } },
      { ...job, id: "j2", title: "Nurse", decisions: noDecisions },
      {
        ...job,
        id: "j3",
        title: "Driver",
        status: "closed",
        decisions: { ...noDecisions, no: 3 },
      },
    ].map((item) => ({ ...item, required_skills: [] }));
    fakeApi({ ...signedIn, "GET /jobs": () => Response.json({ items: jobs, total: 3 }) });
    open("/jobs");
    expect(await screen.findByText("9 of 12 to review, 2 on the shortlist, 1 maybe")).toBeVisible();
    expect(screen.getByText("Nobody compared yet")).toBeVisible();
    expect(screen.getByText("All 3 reviewed, 3 no")).toBeVisible();
    const review = screen.getAllByRole("link", { name: /^Review/ });
    expect(review).toHaveLength(1);
    expect(review[0]).toHaveAttribute("href", "/jobs/j1/matches?list=none");
    const boards = screen.getAllByRole("link", { name: /^Hiring board/ });
    expect(boards).toHaveLength(1);
    expect(boards[0]).toHaveAttribute("href", "/jobs/j1/hiring");
  });

  it("shows status and required skills", async () => {
    const summary = { ...job, required_skills: ["SQL", "Python"], decisions: noDecisions };
    fakeApi({ ...signedIn, "GET /jobs": () => Response.json({ items: [summary], total: 1 }) });
    open("/jobs");
    expect(await screen.findByRole("link", { name: "Data Analyst" })).toBeVisible();
    expect(screen.getByText("SQL, Python")).toBeVisible();
    expect(screen.getByText("Draft")).toBeVisible();
  });
});

describe("adding a job", () => {
  it("sends the description and shows what was found", async () => {
    const calls = fakeApi({ ...shown, "POST /jobs": () => Response.json(job, { status: 201 }) });
    const { user, router } = open("/jobs/new");
    await user.type(await screen.findByLabelText("Job description"), "Strong SQL skills");
    await user.click(screen.getByRole("button", { name: "Read requirements" }));
    expect(await screen.findByRole("heading", { name: "Data Analyst" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/jobs/j1");
    expect(calls.find((c) => c.endpoint === "POST /jobs")?.body).toEqual({
      title: null,
      description: "Strong SQL skills",
    });
  });

  it("asks for a title when none was found", async () => {
    fakeApi({
      ...signedIn,
      "POST /jobs": () => failure(422, [{ loc: ["body", "title"], msg: "No job title was found." }]),
    });
    const { user } = open("/jobs/new");
    await user.type(await screen.findByLabelText("Job description"), "Python");
    await user.click(screen.getByRole("button", { name: "Read requirements" }));
    expect(await screen.findByText("No job title was found.")).toBeVisible();
    expect(screen.getByLabelText("Job title")).toBeInvalid();
    expect(screen.getByLabelText("Job title")).toHaveFocus();
    expect(screen.getByLabelText("Job description")).toHaveValue("Python");
  });

  it("does not send an empty description", async () => {
    const calls = fakeApi(signedIn);
    const { user } = open("/jobs/new");
    await user.click(await screen.findByRole("button", { name: "Read requirements" }));
    expect(await screen.findByText("Paste the job description.")).toBeVisible();
    expect(calls.map((c) => c.endpoint)).not.toContain("POST /jobs");
  });
});

describe("reviewing a job", () => {
  it("groups requirements, and shows the evidence of the ones to check", async () => {
    fakeApi(shown);
    open("/jobs/j1");
    await screen.findByRole("heading", { name: "Data Analyst" });
    expect(section("Required skills").getByText("SQL")).toBeVisible();
    expect(section("Required skills").queryByText("Strong SQL skills")).not.toBeInTheDocument();
    expect(section("Preferred skills").getByText("Tableau or Looker")).toBeVisible();
    expect(section("Preferred skills").getByText("Check this")).toBeVisible();
    expect(section("Experience").getByText("At least 3 years with SQL")).toBeVisible();
    expect(section("Education").getByText("None found.")).toBeVisible();
  });

  it("opens the job only when asked", async () => {
    const calls = fakeApi({
      ...shown,
      "PATCH /jobs/j1": () => Response.json({ ...job, status: "open" }),
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1");
    await user.click(await screen.findByRole("button", { name: "Open for matching" }));
    const more = screen.getByRole("button", { name: "More actions" });
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Open for matching" })).not.toBeInTheDocument(),
    );
    await user.click(more);
    expect(screen.getByRole("button", { name: "Close job" })).toBeVisible();
    expect(calls.find((c) => c.endpoint === "PATCH /jobs/j1")?.body).toEqual({ status: "open" });
  });

  it("closes the job from the menu, and keeps the place of the keyboard", async () => {
    let status = "open";
    const calls = fakeApi({
      ...shown,
      "GET /jobs/j1": () => Response.json({ ...job, status }),
      "PATCH /jobs/j1": () => {
        status = "closed";
        return Response.json({ ...job, status });
      },
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1");
    const more = await screen.findByRole("button", { name: "More actions" });
    await user.click(more);
    await user.click(screen.getByRole("button", { name: "Close job" }));
    expect(more).toHaveFocus();
    expect(await screen.findByRole("button", { name: "Reopen job" })).toBeVisible();
    expect(calls.find((c) => c.endpoint === "PATCH /jobs/j1")?.body).toEqual({ status: "closed" });
  });

  it("reports lines about personal characteristics", async () => {
    const flagged = { ...job, left_out: ["Must be under 35 years old"] };
    fakeApi({ ...signedIn, "GET /jobs/j1": () => Response.json(flagged) });
    open("/jobs/j1");
    expect(await screen.findByText("Must be under 35 years old")).toBeVisible();
    expect(screen.getByText(/does not use personal characteristics/)).toBeVisible();
  });

  it("warns before replacing requirements after the description changed", async () => {
    const outdated = { ...job, requirements_outdated: true };
    const calls = fakeApi({
      ...signedIn,
      "GET /jobs/j1": () => Response.json(outdated),
      "POST /jobs/j1/analyze": () => Response.json(job),
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1");
    await user.click(await screen.findByRole("button", { name: "Read requirements again" }));
    expect(calls.map((c) => c.endpoint)).not.toContain("POST /jobs/j1/analyze");
    const dialog = await screen.findByRole("dialog", { name: "Read requirements again?" });
    await user.click(within(dialog).getByRole("button", { name: "Replace requirements" }));
    expect(await screen.findByText(/Check the requirements against/)).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("asks before deleting", async () => {
    fakeApi({
      ...shown,
      "DELETE /jobs/j1": () => new Response(null, { status: 204 }),
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1");
    await user.click(await screen.findByRole("button", { name: "More actions" }));
    await user.click(screen.getByRole("button", { name: "Delete" }));
    const dialog = await screen.findByRole("dialog", { name: "Delete Data Analyst?" });
    await user.click(within(dialog).getByRole("button", { name: "Delete job" }));
    expect(await screen.findByText("Add your first job")).toBeVisible();
  });

  it("says what is lost with a job, and offers to close it instead", async () => {
    let status = "open";
    const calls = fakeApi({
      ...shown,
      "GET /jobs/j1": () => Response.json({ ...job, status }),
      "GET /jobs/j1/hiring": () => Response.json({ people: [{}, {}] }),
      "PATCH /jobs/j1": () => {
        status = "closed";
        return Response.json({ ...job, status });
      },
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1");
    await user.click(await screen.findByRole("button", { name: "More actions" }));
    await user.click(screen.getByRole("button", { name: "Delete" }));
    const dialog = within(await screen.findByRole("dialog", { name: "Delete Data Analyst?" }));
    expect(await dialog.findByText(/interview dates and notes of 2 people/)).toBeVisible();
    await user.click(dialog.getByRole("button", { name: "Close it instead" }));
    expect(await screen.findByRole("button", { name: "Reopen job" })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(calls.map((call) => call.endpoint)).not.toContain("DELETE /jobs/j1");
  });

  it("explains a requirement to check, and takes the mark away when it is right", async () => {
    const calls = fakeApi({
      ...shown,
      "POST /jobs/j1/requirements/r2/confirm": () =>
        Response.json({
          ...job,
          requirements: job.requirements.map((item) => ({ ...item, confidence: "high" })),
        }),
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1");
    await user.click(await screen.findByRole("button", { name: "Check this: Tableau or Looker" }));
    const dialog = within(screen.getByRole("dialog", { name: "Was this read correctly?" }));
    expect(dialog.getByRole("link", { name: "Correct it" })).toHaveAttribute(
      "href",
      "/jobs/j1/requirements",
    );
    await user.click(dialog.getByRole("button", { name: "This is right" }));
    expect(await screen.findByText("Checked")).toHaveFocus();
    expect(screen.queryByText("Check this")).not.toBeInTheDocument();
    expect(calls.map((call) => call.endpoint)).toContain("POST /jobs/j1/requirements/r2/confirm");
  });

  it("links the ranking and the hiring board", async () => {
    fakeApi(shown);
    open("/jobs/j1");
    const views = within(await screen.findByRole("navigation", { name: "This job" }));
    expect(views.getByRole("link", { name: "Hiring" })).toHaveAttribute("href", "/jobs/j1/hiring");
  });

  it("says when a job does not exist", async () => {
    fakeApi({ ...signedIn, "GET /jobs/x": () => failure(404, "Job not found.") });
    open("/jobs/x");
    expect(await screen.findByRole("heading", { name: "Job not found" })).toBeVisible();
  });
});

describe("editing requirements", () => {
  it("sends every requirement unchanged when nothing was edited", () => {
    const { requirements } = toRequirements(toForm(job), job);
    expect(requirements.map((r) => [r.id, r.importance])).toEqual([
      ["r1", "required"],
      ["r2", "preferred"],
      ["r3", "required"],
      ["r4", "required"],
    ]);
    expect(requirements[1]?.skills).toEqual(["Tableau", "Looker"]);
  });

  it("keeps the evidence of a skill that moves from preferred to required", () => {
    const form = { ...toForm(job), required_skills: "tableau or looker\nPython", preferred_skills: "" };
    const { requirements } = toRequirements(form, job);
    expect(requirements.slice(0, 2)).toMatchObject([
      { id: "r2", importance: "required" },
      { id: null, skills: ["Python"] },
    ]);
  });

  it("asks before leaving with changes that are not saved", async () => {
    fakeApi({ ...shown, "GET /jobs": emptyList });
    const { user, router } = open("/jobs/j1/requirements");
    await user.type(await screen.findByLabelText("Required skills"), "\nExcel");
    await user.click(screen.getByRole("link", { name: "Candidates" }));
    const ask = async () =>
      within(await screen.findByRole("dialog", { name: "Leave without saving?" }));
    await user.click((await ask()).getByRole("button", { name: "Keep editing" }));
    expect(screen.getByLabelText("Required skills")).toHaveValue("SQL\nExcel");
    await user.click(screen.getByRole("link", { name: "Jobs" }));
    await user.click((await ask()).getByRole("button", { name: "Leave without saving" }));
    expect(await screen.findByText("Add your first job")).toBeVisible();
    expect(router.state.location.pathname).toBe("/jobs");
  });

  it("shows the description next to the form", async () => {
    fakeApi(shown);
    open("/jobs/j1/requirements");
    const text = await screen.findByRole("region", { name: "Job description", hidden: true });
    expect(text).toHaveTextContent("Strong SQL skills");
  });

  it("saves corrections", async () => {
    const calls = fakeApi({
      ...shown,
      "PUT /jobs/j1/requirements": () => Response.json(job),
      "GET /jobs": emptyList,
    });
    const { user } = open("/jobs/j1/requirements");
    await user.type(await screen.findByLabelText("Required skills"), "\nReact or Angular");
    const years = screen.getByLabelText("Minimum years");
    await user.clear(years);
    await user.type(years, "1.5");
    await user.selectOptions(screen.getByLabelText("Importance"), "preferred");
    await user.click(screen.getByRole("button", { name: "Add education" }));
    const education = within(screen.getByRole("group", { name: "Education 1" }));
    await user.type(education.getByLabelText("Description"), "BSc");
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    expect(await screen.findByText("Changes saved")).toBeVisible();
    const body = calls.find((c) => c.endpoint.startsWith("PUT"))?.body as {
      requirements: Requirement[];
    };
    expect(body.requirements).toMatchObject([
      { id: "r1", skills: ["SQL"] },
      { id: null, kind: "skill", importance: "required", skills: ["React", "Angular"] },
      { id: "r2" },
      { id: "r3", minimum_years: 1.5, importance: "preferred", skills: ["SQL"] },
      { id: null, kind: "education", text: "BSc", minimum_years: null },
      { id: "r4" },
    ]);
  });

  it("checks years before sending", async () => {
    const calls = fakeApi(shown);
    const { user } = open("/jobs/j1/requirements");
    await user.type(await screen.findByLabelText("Minimum years"), " or so");
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    expect(await screen.findByText(/Use a number from 0 to 60/)).toBeVisible();
    expect(calls.some((c) => c.endpoint.startsWith("PUT"))).toBe(false);
  });

  it("shows a server problem at the box it is about", async () => {
    fakeApi({
      ...shown,
      "PUT /jobs/j1/requirements": () =>
        failure(422, [
          { loc: ["body", "requirements", 2], msg: "Value error, This mentions a characteristic." },
        ]),
    });
    const { user } = open("/jobs/j1/requirements");
    await user.click(await screen.findByRole("button", { name: "Save changes" }));
    expect(await screen.findByText("This mentions a characteristic.")).toBeVisible();
    const experience = within(screen.getByRole("group", { name: "Experience 1" }));
    expect(experience.getByLabelText("Description")).toBeInvalid();
  });
});
