import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { HiringDetail, HiringEntry, HiringPerson } from "./api";
import { daysSince, fieldValue, hiredAfter, shortMoment, stageBefore, waitingDays } from "./stages";

const ago = (days: number) => {
  const day = new Date();
  day.setDate(day.getDate() - days);
  return day.toISOString();
};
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
const priya: HiringPerson = {
  candidate_id: "c1",
  candidate_name: "Priya Nair",
  latest_title: "Senior Data Analyst",
  match_id: "m1",
  score: 0.77,
  stage: "shortlisted",
  shortlisted_at: ago(1),
  since: ago(1),
  last_activity: ago(1),
  interview_at: null,
  latest_note: null,
};
const omar: HiringPerson = {
  ...priya,
  candidate_id: "c2",
  candidate_name: "Omar Aziz",
  match_id: null,
  score: null,
  stage: "contacted",
  since: ago(9),
  last_activity: ago(9),
  latest_note: "Sent an email",
};
const contact = {
  email: "priya@example.com",
  phone: "+1 (202) 555-0142",
  resume_id: "r1",
};

/** A server that remembers what it was told, like the real one. */
function server(people: HiringPerson[] = [priya, omar], extra = {}) {
  const state = {
    people: people.map((person): HiringDetail => ({ ...person, ...contact, entries: [] })),
  };
  const find = (id: string) => state.people.find((person) => person.candidate_id === id)!;
  const add = (id: string, entry: Partial<HiringEntry>) => {
    const made = { id: `e${Math.random()}`, note: null, stage: null, created_at: ago(0), ...entry };
    find(id).entries = [made, ...find(id).entries];
    return made;
  };
  const each = Object.fromEntries(
    people.flatMap(({ candidate_id: id }) => [
      [`GET /jobs/j1/hiring/${id}`, () => Response.json(find(id))],
      [
        `PATCH /jobs/j1/hiring/${id}`,
        (init: RequestInit) => {
          const change = JSON.parse(init.body as string);
          Object.assign(find(id), change);
          if (change.stage) {
            find(id).since = ago(0);
            add(id, { stage: change.stage });
          }
          return new Response(null, { status: 204 });
        },
      ],
      [
        `POST /jobs/j1/hiring/${id}/notes`,
        (init: RequestInit) => {
          const note = JSON.parse(init.body as string).text;
          find(id).latest_note = note;
          return Response.json(add(id, { id: "n1", note }), { status: 201 });
        },
      ],
      [
        `DELETE /jobs/j1/hiring/${id}/notes/n1`,
        () => {
          find(id).entries = find(id).entries.filter((entry) => entry.id !== "n1");
          return new Response(null, { status: 204 });
        },
      ],
    ]),
  );
  return fakeApi({
    "POST /auth/refresh": () => session(),
    "GET /jobs/j1": () => Response.json(job),
    "GET /jobs/j1/hiring": () => Response.json({ people: state.people }),
    ...each,
    ...extra,
  });
}
const column = async (name: string) =>
  within((await screen.findByRole("heading", { name: new RegExp(`^${name}`) })).closest("section")!);
// What is said to screen readers is also in the list of what happened.
const unheard = { ignore: "[data-announcer]" };
const panel = async () => within(await screen.findByRole("dialog", { name: "Chosen person" }));

describe("dates on the board", () => {
  const now = new Date("2026-12-24T08:00:00");

  it("counts days on the calendar", () => {
    expect(daysSince("2026-12-24T00:10:00", now)).toBe(0);
    expect(daysSince("2026-12-23T23:50:00", now)).toBe(1);
    expect(daysSince("2026-12-15T12:00:00", now)).toBe(9);
    expect(daysSince("2026-12-25T12:00:00", now)).toBe(0); // a clock that runs ahead
  });

  it("says who is waiting, unless there is no hurry", () => {
    const old = { ...priya, last_activity: "2026-12-18T12:00:00" };
    expect(waitingDays(old, now)).toBe(6);
    expect(waitingDays({ ...old, last_activity: "2026-12-19T12:00:00" }, now)).toBeNull();
    expect(waitingDays({ ...old, stage: "hired" }, now)).toBeNull();
    expect(waitingDays({ ...old, stage: "not_selected" }, now)).toBeNull();
    expect(waitingDays({ ...old, stage: "interview" }, now)).toBe(6);
    const dated = { ...old, stage: "interview", interview_at: "2026-12-29T11:00:00" } as const;
    expect(waitingDays(dated, now)).toBeNull();
  });

  it("says how long it took to hire someone", () => {
    const hired = (from: string, to: string) =>
      hiredAfter({ ...priya, stage: "hired", shortlisted_at: from, since: to });
    expect(hired("2026-12-01T15:00:00", "2026-12-24T09:00:00")).toBe("Hired 23 days after the shortlist");
    expect(hired("2026-12-23T15:00:00", "2026-12-24T09:00:00")).toBe("Hired 1 day after the shortlist");
    expect(hired("2026-12-24T08:00:00", "2026-12-24T09:00:00")).toBe("Hired on the day of the shortlist");
    // Back on the shortlist after they were hired: the dates do not belong together.
    expect(hired("2026-12-24T09:00:00", "2026-12-01T09:00:00")).toMatch(/^Here /);
  });

  it("writes moments in the reader's own time", () => {
    expect(shortMoment("2026-12-29T11:00:00")).toBe("Tue 29 Dec, 11:00");
    expect(fieldValue("2026-12-29T11:00:00")).toBe("2026-12-29T11:00");
  });

  it("knows where someone was before they were not selected", () => {
    const moves = (...stages: HiringEntry["stage"][]) =>
      ({
        entries: stages.map((stage) => ({ id: "", note: stage ? null : "Hi", stage, created_at: "" })),
      }) as unknown as HiringDetail;
    expect(stageBefore(moves("not_selected", null, "interview", "contacted"))).toBe("interview");
    expect(stageBefore(moves("not_selected"))).toBe("shortlisted");
  });
});

describe("the hiring board", () => {
  it("puts everyone in the column of their stage", async () => {
    server();
    open("/jobs/j1/hiring");
    const shortlisted = await column("Shortlisted");
    expect(shortlisted.getByRole("link", { name: "Priya Nair" })).toBeVisible();
    expect(shortlisted.getByText(/77%/)).toBeVisible();
    expect(shortlisted.getByText("Here since yesterday")).toBeVisible();
    const contacted = await column("Contacted");
    expect(contacted.getByText("Sent an email")).toBeVisible();
    expect(contacted.getByText("Waiting 9 days")).toBeVisible();
    expect((await column("Offer")).getByText("Nobody here")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ranking" })).toHaveAttribute("href", "/jobs/j1/matches");
    expect(screen.getByRole("link", { name: "Hiring" })).toHaveAttribute("aria-current", "page");
  });

  it("explains an empty board", async () => {
    server([]);
    open("/jobs/j1/hiring");
    expect(await screen.findByText("Nobody is on the shortlist yet")).toBeVisible();
    expect(screen.getByRole("link", { name: "Open the ranking" })).toHaveAttribute(
      "href",
      "/jobs/j1/matches",
    );
  });

  it("can be loaded again when it failed", async () => {
    let works = false;
    server([priya], {
      "GET /jobs/j1/hiring": () =>
        works ? Response.json({ people: [priya] }) : failure(500, "It did not work."),
    });
    const { user } = open("/jobs/j1/hiring");
    expect(await screen.findByRole("alert")).toHaveTextContent("It did not work.");
    works = true;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("link", { name: "Priya Nair" })).toBeVisible();
  });

  const carry = { effectAllowed: "", setData: () => {} };

  it("moves someone who is dragged to another column", async () => {
    const calls = server();
    open("/jobs/j1/hiring");
    const card = (await screen.findByRole("link", { name: "Priya Nair" })).closest("li")!;
    fireEvent.dragStart(card, { dataTransfer: carry });
    const offer = screen.getByRole("heading", { name: /^Offer/ }).closest("section")!;
    fireEvent.dragOver(offer);
    fireEvent.drop(offer);
    expect(await within(offer).findByRole("link", { name: "Priya Nair" })).toBeVisible();
    const sent = calls.filter((call) => call.endpoint.startsWith("PATCH"));
    expect(sent.map((call) => call.body)).toEqual([{ stage: "offer" }]);
  });

  it("marks who is hired, and draws it only for someone who was hired just now", async () => {
    const nora: HiringPerson = {
      ...omar,
      candidate_name: "Nora Lind",
      stage: "hired",
      shortlisted_at: ago(33),
      since: ago(2),
    };
    server([{ ...priya, shortlisted_at: ago(23) }, nora]);
    open("/jobs/j1/hiring");
    expect(await screen.findByText("Hired 31 days after the shortlist")).toBeVisible();
    expect(document.querySelector(".pen")).toBeNull();
    const card = screen.getByRole("link", { name: "Priya Nair" }).closest("li")!;
    fireEvent.dragStart(card, { dataTransfer: carry });
    fireEvent.drop(screen.getByRole("heading", { name: /^Hired/ }).closest("section")!);
    expect(await screen.findByText("Hired 23 days after the shortlist")).toBeVisible();
    expect(document.querySelectorAll(".pen")).toHaveLength(1);
  });

  it("puts someone back when the move was not saved, and says why", async () => {
    server([priya], {
      "PATCH /jobs/j1/hiring/c1": () => failure(409, "This person is not on the shortlist."),
    });
    open("/jobs/j1/hiring");
    const card = (await screen.findByRole("link", { name: "Priya Nair" })).closest("li")!;
    fireEvent.dragStart(card, { dataTransfer: carry });
    fireEvent.drop(screen.getByRole("heading", { name: /^Hired/ }).closest("section")!);
    expect(await screen.findByRole("alert")).toHaveTextContent("not on the shortlist");
    const shortlisted = await column("Shortlisted");
    expect(await shortlisted.findByRole("link", { name: "Priya Nair" })).toBeVisible();
  });
});

describe("one person on the board", () => {
  it("opens with their contact details, and closes again", async () => {
    server();
    const { user, router } = open("/jobs/j1/hiring");
    await user.click(await screen.findByRole("link", { name: "Priya Nair" }));
    const person = await panel();
    expect(await person.findByRole("button", { name: "Message" })).toBeVisible();
    expect(person.getByText("priya@example.com, +1 (202) 555-0142")).toBeVisible();
    expect(person.getByRole("link", { name: "Call" })).toHaveAttribute("href", "tel:+12025550142");
    expect(person.getByRole("link", { name: "Resume" })).toHaveAttribute("href", "/resumes/r1");
    expect(person.getByRole("link", { name: "77% fit" })).toHaveAttribute("href", "/matches/m1");
    expect(person.getByText("Put on the shortlist")).toBeVisible();
    await user.click(person.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(router.state.location.search).toBe("");
  });

  it("says what is missing from the contact details", async () => {
    const odd = { ...priya, ...contact, phone: null, entries: [] };
    server([priya], { "GET /jobs/j1/hiring/c1": () => Response.json(odd) });
    open("/jobs/j1/hiring?person=c1");
    expect(await screen.findByText("No phone number was found.")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Call" })).not.toBeInTheDocument();
  });

  it("goes to the next stage, off the board and back to where they were", async () => {
    server();
    const { user } = open("/jobs/j1/hiring?person=c1");
    const person = await panel();
    await user.click(await person.findByRole("button", { name: "Move to Contacted" }));
    expect(await person.findByText("Moved to Contacted", unheard)).toBeVisible();
    await user.selectOptions(person.getByRole("combobox", { name: "Stage" }), "Offer");
    expect(await person.findByText("Moved to Offer", unheard)).toBeVisible();
    await user.click(person.getByRole("button", { name: "Not selected" }));
    expect(await screen.findByText("Not selected (1)")).toBeInTheDocument();
    await user.click(await person.findByRole("button", { name: "Put back in Offer" }));
    expect(await person.findByRole("button", { name: "Move to Hired" })).toBeVisible();
    await waitFor(() => expect(screen.queryByText("Not selected (1)")).not.toBeInTheDocument());
  });

  it("moves someone one stage on a double click, and says so", async () => {
    server();
    const { user } = open("/jobs/j1/hiring?person=c1");
    const person = await panel();
    await user.dblClick(await person.findByRole("button", { name: "Move to Contacted" }));
    expect(await person.findByRole("button", { name: "Move to Interview" })).toBeVisible();
    await waitFor(() => expect(person.getAllByText("Moved to Contacted")).toHaveLength(2));
    expect(person.queryByText("Moved to Interview")).not.toBeInTheDocument();
  });

  it("asks before leaving with a note that was not saved", async () => {
    server();
    const { user, router } = open("/jobs/j1/hiring?person=c1");
    const person = await panel();
    await user.type(await person.findByRole("textbox", { name: /note/i }), "Call on Monday");
    await user.click(person.getByRole("link", { name: "Resume" }));
    const dialog = within(await screen.findByRole("dialog", { name: "Leave without saving?" }));
    await user.click(dialog.getByRole("button", { name: "Keep editing" }));
    expect(router.state.location.pathname).toBe("/jobs/j1/hiring");
    expect((await panel()).getByRole("textbox", { name: /note/i })).toHaveValue("Call on Monday");
  });

  it("sets, changes and removes an interview date", async () => {
    const calls = server([{ ...priya, stage: "interview" }]);
    const { user } = open("/jobs/j1/hiring?person=c1");
    const person = await panel();
    await user.click(await person.findByRole("button", { name: "Set a date" }));
    const field = person.getByLabelText("Interview date and time");
    fireEvent.change(field, { target: { value: "2099-12-29T11:00" } });
    await user.click(person.getByRole("button", { name: "Save date" }));
    expect(await person.findByText("Tuesday 29 December, 11:00")).toBeVisible();
    expect(screen.getByText("Tue 29 Dec, 11:00")).toBeInTheDocument();
    await user.click(person.getByRole("button", { name: /^Change/ }));
    expect(person.getByLabelText("Interview date and time")).toHaveValue("2099-12-29T11:00");
    await user.click(person.getByRole("button", { name: "Remove date" }));
    expect(await person.findByText("No interview date yet")).toBeVisible();
    expect(person.getByRole("button", { name: "Set a date" })).toHaveFocus();
    const sent = calls.filter((call) => call.endpoint.startsWith("PATCH"));
    expect(sent.map((call) => call.body)).toEqual([
      { interview_at: new Date("2099-12-29T11:00").toISOString() },
      { interview_at: null },
    ]);
  });

  it("says when an interview has already been", async () => {
    server([{ ...priya, stage: "interview", interview_at: "2020-01-07T11:00:00" }]);
    open("/jobs/j1/hiring");
    const interview = await column("Interview");
    expect(interview.getByText("was Tue 7 Jan, 11:00")).toBeVisible();
  });

  it("keeps notes, shows the newest on the card and deletes one after asking", async () => {
    server([priya]);
    const { user } = open("/jobs/j1/hiring?person=c1");
    const person = await panel();
    const field = await person.findByRole("textbox", { name: "Notes" });
    expect(person.queryByRole("button", { name: "Save note" })).not.toBeInTheDocument();
    await user.type(field, "Strong SQL");
    await user.click(person.getByRole("button", { name: "Save note" }));
    expect(await person.findByRole("button", { name: /Delete the note/ })).toBeVisible();
    await waitFor(() => expect(field).toHaveValue(""));
    expect(field).toHaveFocus();
    expect(screen.getAllByText("Strong SQL")).toHaveLength(2);
    await user.click(person.getByRole("button", { name: /Delete the note/ }));
    const question = within(screen.getByRole("dialog", { name: "Delete this note?" }));
    await user.click(question.getByRole("button", { name: "Delete note" }));
    await waitFor(() =>
      expect(person.queryByRole("button", { name: /Delete the note/ })).not.toBeInTheDocument(),
    );
  });

  it("does not lose a note that was not saved", async () => {
    server([priya], { "POST /jobs/j1/hiring/c1/notes": () => failure(500, "Try that again.") });
    const { user } = open("/jobs/j1/hiring?person=c1");
    let person = await panel();
    await user.type(await person.findByRole("textbox", { name: "Notes" }), "Call back");
    await user.click(person.getByRole("button", { name: "Save note" }));
    expect(await person.findByRole("alert")).toHaveTextContent("Try that again.");
    await user.click(person.getByRole("button", { name: "Close" }));
    await user.click(await screen.findByRole("link", { name: "Priya Nair" }));
    person = await panel();
    expect(await person.findByRole("textbox", { name: "Notes" })).toHaveValue("Call back");
  });

  it("explains when someone is no longer on the shortlist", async () => {
    server([omar], {
      "GET /jobs/j1/hiring/c1": () =>
        failure(404, "This person is not on the shortlist for this job."),
    });
    open("/jobs/j1/hiring?person=c1");
    expect(await (await panel()).findByRole("alert")).toHaveTextContent("not on the shortlist");
  });
});

describe("sharing the shortlist", () => {
  let saved: { name: string; size: number }[] = [];
  beforeEach(() => {
    saved = [];
    let size = 0;
    vi.stubGlobal(
      "URL",
      class extends URL {
        static override createObjectURL(file: Blob) {
          size = file.size;
          return "blob:file";
        }
        static override revokeObjectURL() {}
      },
    );
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      saved.push({ name: this.download, size });
    });
  });
  const file = { "GET /jobs/j1/hiring/file": () => new Response("file") };
  const asked = (calls: ReturnType<typeof server>) =>
    calls
      .filter((call) => call.endpoint.endsWith("/file"))
      .map((call) => Object.fromEntries(new URLSearchParams(call.query)));
  const share = async (user: ReturnType<typeof open>["user"]) => {
    await user.click(await screen.findByRole("button", { name: "Share shortlist" }));
    return within(screen.getByRole("dialog", { name: "Share shortlist" }));
  };

  it("makes a PDF without private details unless they are ticked", async () => {
    const calls = server([priya, omar], file);
    const { user } = open("/jobs/j1/hiring");
    const dialog = await share(user);
    expect(dialog.getByText(/about these 2 people/)).not.toHaveTextContent("left out");
    expect(dialog.getByRole("radio", { name: /^PDF/ })).toBeChecked();
    for (const box of dialog.getAllByRole("checkbox")) expect(box).not.toBeChecked();
    await user.click(dialog.getByRole("button", { name: "Download PDF" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(saved).toEqual([{ name: "Shortlist for Data Analyst.pdf", size: 4 }]);
    const time_zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    expect(asked(calls)).toEqual([{ kind: "pdf", contact: "false", notes: "false", time_zone }]);
  });

  it("makes an Excel file with what was ticked", async () => {
    const calls = server([priya, omar], file);
    const { user } = open("/jobs/j1/hiring");
    const dialog = await share(user);
    await user.click(dialog.getByRole("radio", { name: /^Excel/ }));
    await user.click(dialog.getByRole("checkbox", { name: /Email addresses/ }));
    await user.click(dialog.getByRole("checkbox", { name: "Your notes" }));
    await user.click(dialog.getByRole("button", { name: "Download Excel" }));
    await waitFor(() => expect(saved[0]?.name).toBe("Shortlist for Data Analyst.xlsx"));
    expect(asked(calls)[0]).toMatchObject({ kind: "excel", contact: "true", notes: "true" });
  });

  it("counts only the people who go in the file", async () => {
    server([priya, { ...omar, stage: "not_selected" }], file);
    const { user } = open("/jobs/j1/hiring");
    const dialog = await share(user);
    expect(dialog.getByText(/about this person/)).toHaveTextContent(
      "People you did not select are left out.",
    );
    await user.click(dialog.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(saved).toEqual([]);
  });

  it("is not offered when nobody would be in the file", async () => {
    server([{ ...priya, stage: "not_selected" }], file);
    open("/jobs/j1/hiring");
    expect(await screen.findByText("Not selected (1)")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Share shortlist" })).not.toBeInTheDocument();
  });

  it("stays open and says why when the file was not made", async () => {
    let answer = () => failure(503, "Making this file took too long. Try again.");
    server([priya], { "GET /jobs/j1/hiring/file": () => answer() });
    const { user } = open("/jobs/j1/hiring");
    const dialog = await share(user);
    await user.click(dialog.getByRole("button", { name: "Download PDF" }));
    expect(await dialog.findByRole("alert")).toHaveTextContent("took too long");
    answer = () => new Response("");
    await user.click(dialog.getByRole("button", { name: "Download PDF" }));
    await waitFor(() =>
      expect(dialog.getByRole("alert")).toHaveTextContent("A download manager on this computer"),
    );
    expect(saved).toEqual([]);
  });
});
