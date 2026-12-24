import { screen, waitFor, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { ana, failure, fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";

const signedIn = { "POST /auth/refresh": () => session() };
const done = () => new Response(null, { status: 204 });
const WRONG = "This is not your current password.";

it("changes the name everywhere on the page", async () => {
  const calls = fakeApi({
    ...signedIn,
    "PATCH /auth/me": () => Response.json({ ...ana, full_name: "Ana Reis" }),
  });
  const { user } = open("/settings");
  const name = await screen.findByLabelText("Full name");
  expect(name).toHaveValue("Ana Silva");
  await user.clear(name);
  await user.click(screen.getByRole("button", { name: "Save name" }));
  expect(await screen.findByText("Enter your name.")).toBeVisible();
  await user.type(name, "Ana Reis ");
  await user.click(screen.getByRole("button", { name: "Save name" }));
  expect(await screen.findByText("Name saved.")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Your account" }));
  expect(screen.getByText("Ana Reis")).toBeVisible();
  expect(name).toHaveValue("Ana Reis");
  expect(calls.at(-1)?.body).toEqual({ full_name: "Ana Reis " });
});

it("changes the password and explains a wrong current one", async () => {
  let correct = false;
  const calls = fakeApi({
    ...signedIn,
    "POST /auth/password": () => (correct ? done() : failure(403, WRONG)),
  });
  const { user } = open("/settings");
  const current = await screen.findByLabelText("Current password");
  const next = screen.getByLabelText("New password");
  const save = screen.getByRole("button", { name: "Change password" });
  await user.type(current, "old password 1");
  await user.type(next, "short");
  await user.click(save);
  expect(await screen.findByText("Use at least 12 characters.")).toBeVisible();
  await user.type(next, " but longer now");
  await user.click(save);
  expect(await screen.findByText(WRONG)).toBeVisible();
  expect(current).toBeInvalid();
  correct = true;
  await user.click(save);
  expect(await screen.findByText("Password changed. Other devices are signed out.")).toBeVisible();
  expect(current).toHaveValue("");
  expect(calls.at(-1)?.body).toEqual({
    current_password: "old password 1",
    new_password: "short but longer now",
  });
});

it("deletes the account only after the password, and then says so", async () => {
  let correct = false;
  const calls = fakeApi({
    ...signedIn,
    "POST /auth/delete-account": () => (correct ? done() : failure(403, WRONG)),
  });
  const { router, user } = open("/settings");
  await user.click(await screen.findByRole("button", { name: "Delete account" }));
  let dialog = within(screen.getByRole("dialog"));
  await user.click(dialog.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Delete account" }));
  dialog = within(screen.getByRole("dialog"));
  await user.click(dialog.getByRole("button", { name: "Delete everything" }));
  expect(await dialog.findByText("Enter your password.")).toBeVisible();
  expect(calls.map((call) => call.endpoint)).toEqual(["POST /auth/refresh"]);
  await user.type(dialog.getByLabelText("Password"), "my password");
  await user.click(dialog.getByRole("button", { name: "Delete everything" }));
  expect(await dialog.findByText(WRONG)).toBeVisible();
  correct = true;
  await user.click(dialog.getByRole("button", { name: "Delete everything" }));
  expect(await screen.findByText("Your account and all its data are deleted.")).toBeVisible();
  await waitFor(() => expect(router.state.location.pathname).toBe("/login"));
});
