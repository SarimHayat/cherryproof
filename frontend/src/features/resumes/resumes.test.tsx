import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { emptyList, failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";
import type { Resume } from "./api";

const resume = (changes: Partial<Resume> = {}): Resume => ({
  id: "r1",
  candidate_id: null,
  original_filename: "priya.pdf",
  content_type: "application/pdf",
  size_bytes: 10,
  status: "uploaded",
  error_code: null,
  error_message: null,
  page_count: null,
  used_ocr: false,
  created_at: "2026-12-23T00:00:00Z",
  ...changes,
});
const list = (...items: Resume[]) => Response.json({ items, total: items.length });
const signedIn = { "POST /auth/refresh": () => session() };
const file = (name: string) => new File(["x"], name, { type: "application/pdf" });
const picker = () => screen.findByLabelText(/Choose resumes/);

it("uploads files, reports each problem and follows progress until the profile is ready", async () => {
  let items: Resume[] = [];
  let checks = 0;
  const calls = fakeApi({
    ...signedIn,
    "GET /resumes": () => {
      if (items.length > 0 && ++checks > 1) {
        items = [resume({ status: "processed", candidate_id: "c1" })];
      }
      return list(...items);
    },
    "POST /resumes": () => {
      items = [resume()];
      return Response.json([
        { filename: "priya.pdf", resume: items[0], problem: null },
        {
          filename: "notes.pdf",
          resume: null,
          problem: { code: "unsupported_format", message: "This is not a PDF or Word (.docx) file." },
        },
      ]);
    },
  });
  const { user } = open("/resumes");
  await user.upload(await picker(), [file("priya.pdf"), file("notes.pdf")]);
  expect(await screen.findByText("1 resume uploaded.")).toBeVisible();
  expect(screen.getByText("notes.pdf: This is not a PDF or Word (.docx) file.")).toBeVisible();
  const sent = calls.find((call) => call.endpoint === "POST /resumes")?.body as FormData;
  expect(sent.getAll("files").map((item) => (item as File).name)).toEqual(["priya.pdf", "notes.pdf"]);
  expect(await screen.findByText("Waiting to be read")).toBeVisible();
  const link = await screen.findByRole("link", { name: "Open profile" }, { timeout: 4000 });
  expect(link).toHaveAttribute("href", "/candidates/c1");
});

it("accepts dropped files", async () => {
  const calls = fakeApi({
    ...signedIn,
    "GET /resumes": emptyList,
    "POST /resumes": () => Response.json([]),
  });
  open("/resumes");
  const zone = (await picker()).closest("label")!;
  fireEvent.drop(zone, { dataTransfer: { files: [file("a.pdf")] } });
  await waitFor(() => expect(calls.map((c) => c.endpoint)).toContain("POST /resumes"));
});

it("refuses too many files without sending them", async () => {
  const calls = fakeApi({ ...signedIn, "GET /resumes": emptyList });
  const { user } = open("/resumes");
  await user.upload(
    await picker(),
    Array.from({ length: 21 }, (_, n) => file(`${n}.pdf`)),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent("Choose at most 20 files at a time.");
  expect(calls.map((c) => c.endpoint)).not.toContain("POST /resumes");
});

it("explains a failed upload", async () => {
  fakeApi({
    ...signedIn,
    "GET /resumes": emptyList,
    "POST /resumes": () => failure(413, "This upload is too large."),
  });
  const { user } = open("/resumes");
  await user.upload(await picker(), file("a.pdf"));
  expect(await screen.findByRole("alert")).toHaveTextContent("This upload is too large.");
});

it("lets a failed resume be retried or deleted", async () => {
  let items = [
    resume({ status: "failed", error_code: "corrupted", error_message: "This file is damaged." }),
  ];
  const calls = fakeApi({
    ...signedIn,
    "GET /resumes": () => list(...items),
    "POST /resumes/r1/reprocess": () => Response.json(items[0]),
    "DELETE /resumes/r1": () => {
      items = [];
      return new Response(null, { status: 204 });
    },
  });
  const { user } = open("/resumes");
  expect(await screen.findByText("This file is damaged.")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Try again: priya.pdf" }));
  expect(calls.map((c) => c.endpoint)).toContain("POST /resumes/r1/reprocess");
  await user.click(screen.getByRole("button", { name: "Delete priya.pdf" }));
  const dialog = await screen.findByRole("dialog", { name: "Delete priya.pdf?" });
  await user.click(within(dialog).getByRole("button", { name: "Delete resume" }));
  expect(await screen.findByText(/Uploaded resumes appear here/)).toBeVisible();
});

it("counts the files that are being read, and not the ones from before", async () => {
  const names = ["a.pdf", "b.pdf", "c.pdf"];
  const old = resume({ id: "old", original_filename: "old.pdf", status: "processed" });
  let ready = 0;
  let sent = false;
  const files = () =>
    names.map((name, n) =>
      resume({
        id: name,
        original_filename: name,
        status: n >= ready ? "processing" : name === "c.pdf" ? "failed" : "processed",
        error_message: n < ready && name === "c.pdf" ? "This file is damaged." : null,
      }),
    );
  fakeApi({
    ...signedIn,
    "GET /resumes": () => list(...(sent ? files() : []), old),
    "POST /resumes": () => {
      sent = true;
      ready = 1; // one was ready before the list was asked for again
      return Response.json(files().map((made) => ({ filename: made.original_filename, resume: made })));
    },
  });
  const { user } = open("/resumes");
  const field = await picker();
  expect(await screen.findByText("old.pdf")).toBeVisible();
  expect(screen.queryByText(/of \d+ read|All/)).not.toBeInTheDocument();
  await user.upload(field, names.map(file));
  expect(await screen.findByText("1 of 3 read")).toBeVisible();
  expect(document.querySelector(".pen")).toBeNull();
  ready = 3;
  // The damaged one is finished, but it was not read.
  const heard = await screen.findAllByText("2 of 3 read", {}, { timeout: 4000 });
  expect(heard).toHaveLength(2); // on the page, and for screen readers
  expect(document.querySelectorAll(".pen")).toHaveLength(1);
});
