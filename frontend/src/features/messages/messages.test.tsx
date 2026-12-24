import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { HiringDetail, HiringEntry } from "@/features/hiring/api";
import { failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Message, MessageKind } from "./api";
import { fillIn, inBrackets, unknownWords } from "./fill";
import { moveAfter } from "./kinds";
import { mailLink, whatsAppNumber } from "./links";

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
const priya: HiringDetail = {
  candidate_id: "c1",
  candidate_name: "Priya Nair",
  latest_title: "Senior Data Analyst",
  match_id: null,
  score: null,
  stage: "shortlisted",
  since: "2026-12-23T00:00:00Z",
  last_activity: "2026-12-23T00:00:00Z",
  interview_at: null,
  latest_note: null,
  email: "priya@example.com",
  phone: "+1 (202) 555-0142",
  resume_id: "r1",
  shortlisted_at: "2026-12-23T00:00:00Z",
  entries: [],
};
const text = (kind: MessageKind, subject: string, body: string): Message => ({
  kind,
  subject,
  body,
  original: { subject, body },
});
const texts = [
  text("first_contact", "[Job] role", "Hello [Name],\n\nShall we talk?\n\n[My name]"),
  text("interview", "Interview for the [Job] role", "Hello [Name],\n\nCome on [Interview time]."),
  text("interview_no_date", "Interview for the [Job] role", "Hello [Name],\n\nWhich days suit you?"),
  text("offer", "Offer", "Good news, [Name]!"),
  text("rejection", "About the [Job] role", "Hello [Name],\n\nWe chose others."),
];

/** A server that remembers what it was told, like the real one. */
function server(about: Partial<HiringDetail> = {}, extra = {}) {
  const person: HiringDetail = { ...priya, ...about };
  const messages = structuredClone(texts);
  const add = (entry: Partial<HiringEntry>) => {
    const made = { id: `e${Math.random()}`, note: null, stage: null, created_at: "", ...entry };
    made.created_at = new Date().toISOString();
    person.entries = [made, ...person.entries];
    return made;
  };
  return fakeApi({
    "POST /auth/refresh": () => session(),
    "GET /jobs/j1": () => Response.json(job),
    "GET /jobs/j1/hiring": () => Response.json({ people: [person] }),
    "GET /jobs/j1/hiring/c1": () => Response.json(person),
    "PATCH /jobs/j1/hiring/c1": (init: RequestInit) => {
      Object.assign(person, JSON.parse(init.body as string));
      add({ stage: person.stage });
      return new Response(null, { status: 204 });
    },
    "POST /jobs/j1/hiring/c1/notes": (init: RequestInit) =>
      Response.json(add({ note: JSON.parse(init.body as string).text }), { status: 201 }),
    "GET /settings/messages": () => Response.json({ messages }),
    ...Object.fromEntries(
      messages.map((message) => [
        `PUT /settings/messages/${message.kind}`,
        (init: RequestInit) => Response.json(Object.assign(message, JSON.parse(init.body as string))),
      ]),
    ),
    ...extra,
  });
}
const write = async () => {
  const { user, router } = open("/jobs/j1/hiring?person=c1");
  await user.click(await screen.findByRole("button", { name: "Message" }));
  const dialog = within(await screen.findByRole("dialog", { name: /^Message to/ }));
  await dialog.findByRole("textbox", { name: "Subject" });
  return { user, router, dialog };
};
type Dialog = Awaited<ReturnType<typeof write>>["dialog"];
const body = (dialog: Dialog) => dialog.getByRole("textbox", { name: "Message" });
const link = (dialog: Dialog, name: string) =>
  new URL(dialog.getByRole("link", { name }).getAttribute("href")!);
const sent = (calls: ReturnType<typeof server>) =>
  calls.filter((call) => /^(PATCH|POST) \/jobs/.test(call.endpoint)).map((call) => call.body);

// jsdom cannot go to another address, so a click on a link outside does only what the page does.
beforeEach(() => {
  const stop = (event: MouseEvent) => {
    if ((event.target as Element).closest?.('a[target="_blank"]')) event.preventDefault();
  };
  document.addEventListener("click", stop);
  return () => document.removeEventListener("click", stop);
});

describe("filling in a text", () => {
  const details = { name: "Priya Nair", job: "Analyst", interviewAt: null, me: "Ana" };

  it("puts the details in, however the words are written", () => {
    expect(fillIn("Hello [name], [JOB] / [My name]", details)).toBe("Hello Priya Nair, Analyst / Ana");
    const at = { ...details, interviewAt: "2099-12-29T11:00:00" };
    expect(fillIn("On [Interview time].", at)).toBe("On Tuesday 29 December at 11:00.");
  });

  it("leaves out a name it does not have, and shows what else is missing", () => {
    expect(fillIn("Hello [Name],", { ...details, name: null })).toBe("Hello,");
    expect(fillIn("[Name], hello", { ...details, name: null })).toBe("[Name], hello");
    expect(fillIn("On [Interview time] in [constructor]", details)).toBe(
      "On [Interview time] in [constructor]",
    );
  });

  it("does not fill in what a resume says", () => {
    expect(fillIn("[Name]", { ...details, name: "$& [My name]" })).toBe("$& [My name]");
  });

  it("finds the words it does not know", () => {
    expect(inBrackets("[Name] and [Name], [Place]")).toEqual(["[Name]", "[Place]"]);
    expect(unknownWords("[name] in [Place], [Interview time]")).toEqual(["[Place]"]);
  });
});

describe("links to email and WhatsApp", () => {
  it("does not let a resume add its own commands to an email", () => {
    const { href } = mailLink("a@example.com?bcc=all@example.com&body=hi", "A & B", "1\n2?");
    expect(href).toBe(
      "mailto:a@example.com%3Fbcc%3Dall%40example.com%26body%3Dhi?subject=A%20%26%20B&body=1%0D%0A2%3F",
    );
  });

  it("leaves out a text that is too long for a link", () => {
    expect(mailLink("a@example.com", "Hi", "x".repeat(1900)).hasText).toBe(true);
    const long = mailLink("a@example.com", "Hi", "\u0633".repeat(400)); // six signs for each letter
    expect(long).toEqual({ href: "mailto:a@example.com?subject=Hi", hasText: false });
  });

  it.each([
    ["+92 300 1234567", "923001234567"],
    ["(+92) 300-1234567", "923001234567"],
    ["0092 300 1234567", "923001234567"],
    ["+44 (0)20 7946 0958", "442079460958"],
    ["0300 1234567", null], // which country?
    ["300 1234567", null],
    ["+92 300 1234567 / +92 321 7654321", null],
    ["+92", null],
  ])("reads %s as %s", (phone, number) => {
    expect(whatsAppNumber(phone)).toBe(number);
  });
});

it("only moves people forward, or off the board", () => {
  expect(moveAfter("first_contact", "shortlisted")).toBe("contacted");
  expect(moveAfter("first_contact", "interview")).toBeNull();
  expect(moveAfter("interview", "interview")).toBeNull();
  expect(moveAfter("interview", "not_selected")).toBe("interview");
  expect(moveAfter("offer", "hired")).toBeNull();
  expect(moveAfter("rejection", "offer")).toBe("not_selected");
  expect(moveAfter("rejection", "not_selected")).toBeNull();
});

describe("writing to someone", () => {
  it("has the text ready, opens it in email, and moves them after a yes", async () => {
    const calls = server();
    const { user, dialog } = await write();
    expect(dialog.getByRole("radio", { name: "First contact" })).toBeChecked();
    expect(dialog.getByRole("textbox", { name: "Subject" })).toHaveValue("Data Analyst role");
    expect(body(dialog)).toHaveValue("Hello Priya Nair,\n\nShall we talk?\n\nAna Silva");
    await user.type(body(dialog), " & co");
    const mail = link(dialog, "Open in email");
    expect(mail.pathname).toBe("priya@example.com");
    expect(mail.searchParams.get("subject")).toBe("Data Analyst role");
    expect(mail.searchParams.get("body")).toBe("Hello Priya Nair,\r\n\r\nShall we talk?\r\n\r\nAna Silva & co");
    expect(sent(calls)).toEqual([]);
    await user.click(dialog.getByRole("link", { name: "Open in email" }));
    expect(dialog.getByRole("group", { name: "Did you send it?" })).toHaveFocus();
    expect(dialog.queryByRole("link", { name: "Open in email" })).not.toBeInTheDocument();
    await user.click(dialog.getByRole("button", { name: "Yes, move to Contacted" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: /^Message/ })).toBeNull());
    expect(sent(calls)).toEqual([{ stage: "contacted" }, { text: "Sent a first message by email" }]);
    expect(await screen.findAllByText("Sent a first message by email")).not.toHaveLength(0);
    expect(screen.getByText("Moved to Contacted")).toBeInTheDocument();
  });

  it("opens WhatsApp with the number and the text, and can only note it", async () => {
    const calls = server();
    const { user, dialog } = await write();
    const chat = link(dialog, "WhatsApp");
    expect(chat.origin + chat.pathname).toBe("https://wa.me/12025550142");
    expect(chat.searchParams.get("text")).toBe("Hello Priya Nair,\n\nShall we talk?\n\nAna Silva");
    expect(dialog.getByRole("link", { name: "WhatsApp" })).toHaveAttribute("rel", "noopener noreferrer");
    await user.click(dialog.getByRole("link", { name: "WhatsApp" }));
    await user.click(dialog.getByRole("button", { name: "Yes, only note it" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: /^Message/ })).toBeNull());
    expect(sent(calls)).toEqual([{ text: "Sent a first message by WhatsApp" }]);
  });

  it("changes nothing after a no, and keeps the text", async () => {
    const calls = server();
    const { user, dialog } = await write();
    await user.type(body(dialog), "!");
    await user.click(dialog.getByRole("link", { name: "Open in email" }));
    await user.click(dialog.getByRole("button", { name: "No" }));
    expect(dialog.getByRole("link", { name: "Open in email" })).toBeVisible();
    expect((body(dialog) as HTMLTextAreaElement).value).toMatch(/Ana Silva!$/);
    expect(sent(calls)).toEqual([]);
  });

  it("copies the text, and can still open it elsewhere", async () => {
    const calls = server();
    const { user, dialog } = await write();
    await user.click(dialog.getByRole("button", { name: "Copy" }));
    expect(await dialog.findByRole("button", { name: "Copied" })).toHaveFocus();
    expect(await navigator.clipboard.readText()).toBe("Hello Priya Nair,\n\nShall we talk?\n\nAna Silva");
    expect(dialog.getByRole("link", { name: "WhatsApp" })).toBeVisible();
    await user.click(dialog.getByRole("button", { name: "Yes, only note it" }));
    await waitFor(() => expect(sent(calls)).toEqual([{ text: "Sent a first message" }]));
  });

  it("says so when the browser does not allow copying", async () => {
    server();
    const { user, dialog } = await write();
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("no"));
    await user.click(dialog.getByRole("button", { name: "Copy" }));
    expect(await dialog.findByRole("alert")).toHaveTextContent("could not be copied");
    const field = body(dialog) as HTMLTextAreaElement;
    expect([field.selectionStart, field.selectionEnd]).toEqual([0, field.value.length]);
  });

  it("copies a text that is too long for an email link", async () => {
    server();
    const { user, dialog } = await write();
    const long = "\u0633".repeat(500);
    fireEvent.change(body(dialog), { target: { value: long } });
    expect(link(dialog, "Open in email").searchParams.has("body")).toBe(false);
    await user.click(dialog.getByRole("link", { name: "Open in email" }));
    expect(dialog.getByText(/too long to hand over/)).toBeVisible();
    expect(await navigator.clipboard.readText()).toBe(long);
  });

  it("invites with the date, or asks for one", async () => {
    server({ stage: "interview", interview_at: "2099-12-29T11:00:00" });
    const { dialog } = await write();
    expect(dialog.getByRole("radio", { name: "Interview" })).toBeChecked();
    expect(body(dialog)).toHaveValue("Hello Priya Nair,\n\nCome on Tuesday 29 December at 11:00.");
  });

  it.each([
    [null, "There is no interview date yet"],
    ["2020-01-07T11:00:00", "The interview date has passed"],
  ])("asks which days are possible when the date is %s", async (interview_at, why) => {
    server({ stage: "contacted", interview_at });
    const { dialog } = await write();
    expect(body(dialog)).toHaveValue("Hello Priya Nair,\n\nWhich days suit you?");
    expect(dialog.getByText(new RegExp(why))).toBeVisible();
  });

  it("keeps a changed text while looking at another kind", async () => {
    server({ stage: "not_selected" });
    const { user, dialog } = await write();
    expect(dialog.getByRole("radio", { name: "Rejection" })).toBeChecked();
    await user.type(body(dialog), " Sorry.");
    await user.click(dialog.getByRole("radio", { name: "Offer" }));
    expect(body(dialog)).toHaveValue("Good news, Priya Nair!");
    await user.click(dialog.getByRole("radio", { name: "Rejection" }));
    expect((body(dialog) as HTMLTextAreaElement).value).toMatch(/others\. Sorry\.$/);
  });

  it("warns about what is still between brackets", async () => {
    server({}, {
      "GET /settings/messages": () =>
        Response.json({ messages: [{ ...texts[0], body: "On [Interview time] in [Place]" }, ...texts.slice(1)] }),
    });
    const { user, dialog } = await write();
    expect(dialog.getByText("Still to fill in: [Interview time], [Place]")).toBeVisible();
    await user.clear(body(dialog));
    expect(dialog.queryByText(/Still to fill in/)).not.toBeInTheDocument();
    expect(dialog.getByRole("button", { name: "Copy" })).toBeDisabled();
  });

  it("explains what is missing, and still lets the text be copied", async () => {
    server({ candidate_name: null, email: null, phone: "0300 1234567" });
    const { dialog } = await write();
    expect(body(dialog)).toHaveValue("Hello,\n\nShall we talk?\n\nAna Silva");
    expect(dialog.queryByRole("link", { name: "Open in email" })).not.toBeInTheDocument();
    expect(dialog.queryByRole("link", { name: "WhatsApp" })).not.toBeInTheDocument();
    expect(dialog.getByText("No email address was found in this resume.")).toBeVisible();
    expect(dialog.getByText(/such as \+92\. This resume has 0300 1234567\./)).toBeVisible();
    expect(dialog.getByRole("link", { name: "Change the contact details" })).toHaveAttribute(
      "href",
      "/candidates/c1/edit",
    );
    expect(dialog.getByRole("button", { name: "Copy" })).toBeEnabled();
  });

  it("does not note a message twice when saving failed halfway", async () => {
    let works = false;
    const notes: string[] = [];
    const calls = server({}, {
      "POST /jobs/j1/hiring/c1/notes": (init: RequestInit) => {
        if (!works) return failure(500, "Try that again.");
        notes.push(JSON.parse(init.body as string).text);
        return Response.json({ id: "n1", note: "x", stage: null, created_at: "" }, { status: 201 });
      },
    });
    const { user, dialog } = await write();
    await user.click(dialog.getByRole("link", { name: "Open in email" }));
    await user.click(dialog.getByRole("button", { name: "Yes, move to Contacted" }));
    expect(await dialog.findByRole("alert")).toHaveTextContent("Try that again.");
    works = true;
    await user.click(dialog.getByRole("button", { name: "Yes, move to Contacted" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: /^Message/ })).toBeNull());
    expect(notes).toEqual(["Sent a first message by email"]);
    expect(calls.filter((call) => call.endpoint.startsWith("PATCH")).map((call) => call.body)).toEqual(
      [{ stage: "contacted" }, { stage: "contacted" }],
    );
  });

  it("closes with the cross and leaves the person open", async () => {
    server();
    const { user, dialog } = await write();
    await user.click(dialog.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog", { name: /^Message/ })).not.toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Chosen person" })).toBeVisible();
  });
});

describe("the texts in Settings", () => {
  const subject = () => screen.findByRole("textbox", { name: "Subject" });
  const message = () => screen.getByRole<HTMLTextAreaElement>("textbox", { name: "Message" });
  const saves = (calls: ReturnType<typeof server>) =>
    calls.filter((call) => call.endpoint.startsWith("PUT"));

  it("saves a changed text, which is then used", async () => {
    const calls = server({ stage: "offer" });
    const { user, router } = open("/settings");
    await user.click(await screen.findByRole("link", { name: "Change your messages" }));
    await user.click(await screen.findByRole("radio", { name: "Offer" }));
    expect(screen.queryByRole("button", { name: "Use the original text" })).not.toBeInTheDocument();
    await user.clear(message());
    await user.type(message(), "Welcome, ");
    await user.click(screen.getByRole("button", { name: "[Name]" }));
    expect(message()).toHaveFocus();
    await user.keyboard("!");
    await user.click(screen.getByRole("button", { name: "Save text" }));
    expect(await screen.findByText("Text saved.")).toBeVisible();
    expect(saves(calls)).toMatchObject([
      { endpoint: "PUT /settings/messages/offer", body: { subject: "Offer", body: "Welcome, [Name]!" } },
    ]);
    await router.navigate("/jobs/j1/hiring?person=c1");
    await user.click(await screen.findByRole("button", { name: "Message" }));
    expect(await screen.findByDisplayValue("Welcome, Priya Nair!")).toBeVisible();
  });

  it("puts a word in the field that was used last", async () => {
    server();
    const { user } = open("/settings/messages");
    await user.click(await subject());
    await user.click(screen.getByRole("button", { name: "[My name]" }));
    expect(((await subject()) as HTMLInputElement).value).toContain("[My name]");
    expect(message().value).toBe(texts[0]!.body);
  });

  it("goes back to the original text", async () => {
    const own = { ...texts[0]!, subject: "Mine", body: "Meet in [Place]" };
    server({}, {
      "GET /settings/messages": () => Response.json({ messages: [own, ...texts.slice(1)] }),
    });
    const { user } = open("/settings/messages");
    expect(await subject()).toHaveValue("Mine");
    expect(screen.getByText(/cannot fill in \[Place\]/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Use the original text" }));
    expect(await subject()).toHaveValue("[Job] role");
    expect(screen.queryByText(/cannot fill in/)).not.toBeInTheDocument();
  });

  it("does not save an empty text, and says what is not saved yet", async () => {
    const calls = server();
    const { user } = open("/settings/messages");
    await user.clear(await subject());
    expect(screen.getByText("Write a subject.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Save text" })).toBeDisabled();
    await user.type(await subject(), "Hi");
    await user.click(screen.getByRole("radio", { name: "Rejection" }));
    expect(screen.getByText("Not saved yet: First contact")).toBeVisible();
    await user.click(screen.getByRole("radio", { name: "First contact" }));
    expect(await subject()).toHaveValue("Hi");
    expect(saves(calls)).toEqual([]);
  });

  it("keeps the text when saving failed", async () => {
    server({}, { "PUT /settings/messages/first_contact": () => failure(500, "Try that again.") });
    const { user } = open("/settings/messages");
    await user.type(await subject(), "!");
    await user.click(screen.getByRole("button", { name: "Save text" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Try that again.");
    expect(await subject()).toHaveValue("[Job] role!");
  });
});
