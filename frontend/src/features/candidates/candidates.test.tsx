import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { emptyList, failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Candidate } from "./api";
import { formatExperience, formatMonths, formatPeriod } from "./format";

const origin = { evidence: null, confidence: "high", source: "extracted" } as const;
const candidate: Candidate = {
  id: "c1",
  full_name: "Priya Nair",
  email: "priya@example.com",
  phone: null,
  location: null,
  summary: null,
  field_evidence: {
    full_name: { ...origin, evidence: "Priya Nair" },
    email: { ...origin, evidence: "Leeds | priya@example.com", confidence: "low" },
  },
  skills: [
    { ...origin, id: "s1", name: "Python", category: "language", evidence: "Built Python tools" },
  ],
  education: [],
  work_experience: [
    {
      ...origin,
      id: "w1",
      title: "Data Analyst",
      company: "Contoso",
      start: "2020-01",
      end: "2021-02",
      is_current: false,
      description: "Reports",
      months: 14,
      evidence: "Data Analyst, Contoso  Jan 2020 - Feb 2021",
    },
  ],
  total_months: 14,
  total_is_approximate: false,
  resumes: [],
  same_email: [],
  created_at: "2026-12-23T00:00:00Z",
};
const signedIn = { "POST /auth/refresh": () => session() };
const shown = {
  ...signedIn,
  "GET /candidates/c1": () => Response.json(candidate),
  "GET /candidates/c1/matches": () => Response.json([]),
};

describe("the profile", () => {
  it("shows each detail with its evidence and flags uncertain ones", async () => {
    fakeApi(shown);
    open("/candidates/c1");
    expect(await screen.findByRole("heading", { name: "Priya Nair" })).toBeVisible();
    expect(screen.getByText("Built Python tools")).toBeVisible();
    expect(screen.getByText("Jan 2020 to Feb 2021 (1 year 2 months)")).toBeVisible();
    expect(screen.getAllByText("Check this")).toHaveLength(1);
    // The name's evidence is the name itself, so it is not repeated.
    expect(screen.getAllByText("Priya Nair")).toHaveLength(1);
    expect(screen.getByText("No education found.")).toBeVisible();
  });

  it("shows a resume line once when several details come from it", async () => {
    const line = "Leeds | priya@example.com";
    const tools = "Python, SQL, Excel";
    const skill = { ...origin, category: "language", evidence: tools } as const;
    fakeApi({
      ...shown,
      "GET /candidates/c1": () =>
        Response.json({
          ...candidate,
          location: "Leeds",
          field_evidence: {
            email: { ...origin, evidence: line, confidence: "low" },
            location: { ...origin, evidence: line },
          },
          skills: [
            { ...skill, id: "s1", name: "Python" },
            { ...skill, id: "s2", name: "SQL", confidence: "low" },
          ],
        }),
    });
    open("/candidates/c1");
    expect(await screen.findAllByText(line)).toHaveLength(1);
    expect(screen.getAllByText(tools)).toHaveLength(1);
    expect(screen.getByText("Python")).toBeVisible();
    // A doubtful detail stays marked, also when its line is shared.
    expect(screen.getAllByText("Check this")).toHaveLength(2);
  });

  it("leaves out resume lines that only repeat what was read", async () => {
    const line = "Leeds | priya@example.com";
    const sure = { ...origin, evidence: line, confidence: "high" };
    fakeApi({
      ...shown,
      "GET /candidates/c1": () =>
        Response.json({
          ...candidate,
          total_months: 103,
          location: "Leeds",
          field_evidence: { email: sure, location: sure },
        }),
    });
    open("/candidates/c1");
    expect(await screen.findByText("Leeds")).toBeVisible();
    expect(screen.queryByText(line)).not.toBeInTheDocument();
    expect(screen.getByText(/, 8 years 7 months of experience$/)).toBeVisible();
  });

  it("takes a mark away when the detail is right", async () => {
    const calls = fakeApi({
      ...shown,
      "POST /candidates/c1/confirm": () =>
        Response.json({ ...candidate, field_evidence: { email: { ...origin } } }),
    });
    const { user } = open("/candidates/c1");
    await user.click(
      await screen.findByRole("button", { name: "Check this: priya@example.com" }),
    );
    await user.click(screen.getByRole("button", { name: "This is right" }));
    expect(await screen.findByText("Checked")).toBeVisible();
    expect(calls.find((call) => call.endpoint.endsWith("/confirm"))?.body).toEqual({
      entry: "email",
    });
  });

  it("says when a candidate does not exist", async () => {
    fakeApi({ ...signedIn, "GET /candidates/nope": () => failure(404, "Candidate not found.") });
    open("/candidates/nope");
    expect(await screen.findByRole("heading", { name: "Candidate not found" })).toBeVisible();
  });

  it("asks before deleting, then returns to the list", async () => {
    const calls = fakeApi({
      ...shown,
      "DELETE /candidates/c1": () => new Response(null, { status: 204 }),
      "GET /candidates": emptyList,
    });
    const { user, router } = open("/candidates/c1");
    await user.click(await screen.findByRole("button", { name: "Delete" }));
    await user.click(await screen.findByRole("button", { name: "Cancel" }));
    expect(calls.map((c) => c.endpoint)).not.toContain("DELETE /candidates/c1");
    await user.click(screen.getByRole("button", { name: "Delete" }));
    const dialog = await screen.findByRole("dialog", { name: "Delete Priya Nair?" });
    await user.click(within(dialog).getByRole("button", { name: "Delete candidate" }));
    expect(await screen.findByText("Upload the first resumes")).toBeVisible();
    expect(router.state.location.pathname).toBe("/candidates");
  });
});

describe("downloading the original", () => {
  const resume = {
    id: "r1",
    candidate_id: "c1",
    original_filename: "priya.pdf",
    content_type: "application/pdf",
    size_bytes: 8,
    status: "processed" as const,
    error_code: null,
    error_message: null,
    page_count: 1,
    used_ocr: false,
    created_at: "2026-12-23T00:00:00Z",
  };
  const withFile = { "GET /candidates/c1": () => Response.json({ ...candidate, resumes: [resume] }) };

  it("saves the whole file under its original name", async () => {
    fakeApi({ ...shown, ...withFile, "GET /resumes/r1/file": () => new Response("%PDF-1.7") });
    const saved: { name: string; size?: number }[] = [];
    let size: number | undefined;
    vi.stubGlobal("URL", class extends URL {
      static override createObjectURL(file: Blob) {
        size = file.size;
        return "blob:resume";
      }
      static override revokeObjectURL() {}
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      saved.push({ name: this.download, size });
    });
    const { user } = open("/candidates/c1");
    await user.click(await screen.findByRole("button", { name: "Download priya.pdf" }));
    await vi.waitFor(() => expect(saved).toEqual([{ name: "priya.pdf", size: 8 }]));
    vi.unstubAllGlobals();
  });

  it("does not save an empty file when a download manager takes over", async () => {
    fakeApi({
      ...shown,
      ...withFile,
      "GET /resumes/r1/file": () => new Response(null, { status: 204 }),
    });
    const { user } = open("/candidates/c1");
    await user.click(await screen.findByRole("button", { name: "Download priya.pdf" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A download manager on this computer");
  });
});

describe("editing", () => {
  it("shows the text of the resume next to the form", async () => {
    const resume = { id: "r1", filename: "priya.pdf", created_at: "2026-12-23T00:00:00Z" };
    fakeApi({
      ...shown,
      "GET /candidates/c1": () => Response.json({ ...candidate, resumes: [resume] }),
      "GET /resumes/r1": () => Response.json({ ...resume, extracted_text: "Priya Nair, analyst" }),
    });
    open("/candidates/c1/edit");
    const text = await screen.findByRole("region", { name: "Text of the resume", hidden: true });
    expect(text).toHaveTextContent("Priya Nair, analyst");
  });

  it("sends the corrected profile and confirms it was saved", async () => {
    const calls = fakeApi({
      ...shown,
      "PATCH /candidates/c1": () => Response.json({ ...candidate, full_name: "Priya K. Nair" }),
      "GET /candidates": emptyList,
    });
    const { user } = open("/candidates/c1/edit");
    const name = await screen.findByLabelText("Full name");
    await user.clear(name);
    await user.type(name, "Priya K. Nair");
    await user.type(screen.getByLabelText("Skills, one per line"), "\nSQL");
    await user.click(screen.getByLabelText("This is their current job"));
    await user.click(screen.getByRole("button", { name: "Add education" }));
    await user.type(screen.getByLabelText("Degree"), "BSc");
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    expect(await screen.findByText("Changes saved")).toBeVisible();
    expect(calls.find((c) => c.endpoint === "PATCH /candidates/c1")?.body).toEqual({
      full_name: "Priya K. Nair",
      email: "priya@example.com",
      phone: null,
      location: null,
      summary: null,
      skills: ["Python", "SQL"],
      work_experience: [
        {
          id: "w1",
          title: "Data Analyst",
          company: "Contoso",
          start: "2020-01",
          end: null,
          is_current: true,
          description: "Reports",
        },
      ],
      education: [
        { id: null, degree: "BSc", field_of_study: null, institution: null, start: null, end: null },
      ],
    });
  });

  it("checks dates before sending", async () => {
    const calls = fakeApi(shown);
    const { user } = open("/candidates/c1/edit");
    const start = await screen.findByLabelText("Start");
    await user.clear(start);
    await user.type(start, "January");
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    expect(await screen.findByText(/Use a year and month/)).toBeVisible();
    expect(calls.map((c) => c.endpoint)).not.toContain("PATCH /candidates/c1");
  });

  it("shows a server problem next to the entry it is about", async () => {
    fakeApi({
      ...shown,
      "PATCH /candidates/c1": () =>
        failure(422, [
          {
            loc: ["body", "work_experience", 0],
            msg: "Value error, The end date is before the start date.",
          },
        ]),
    });
    const { user } = open("/candidates/c1/edit");
    await user.click(await screen.findByRole("button", { name: "Save changes" }));
    expect(await screen.findByText("The end date is before the start date.")).toBeVisible();
    expect(screen.getByLabelText("Job title")).toBeInvalid();
  });
});

it("formats dates and durations", () => {
  expect(formatPeriod("2021-03", null, true)).toBe("Mar 2021 to present");
  expect(formatPeriod("2019", "2021-01")).toBe("2019 to Jan 2021");
  expect(formatPeriod(null, "2018")).toBe("2018");
  expect(formatPeriod(null, null)).toBeNull();
  expect(formatMonths(1)).toBe("1 month");
  expect(formatMonths(24)).toBe("2 years");
  expect(formatExperience({ total_months: 84, total_is_approximate: true })).toBe("About 7 years worked");
  expect(formatExperience({ total_months: 0, total_is_approximate: false })).toBe("Experience unknown");
});
