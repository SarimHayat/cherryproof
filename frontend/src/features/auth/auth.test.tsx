import { screen } from "@testing-library/react";
import type userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ana, emptyList, failure, fakeApi as fakeNetwork, quiet, session } from "@/test/fakeApi";
import { open } from "@/test/open";

const fakeApi: typeof fakeNetwork = (handlers) =>
  fakeNetwork({
    "GET /candidates": emptyList,
    "GET /jobs": emptyList,
    "GET /agenda": quiet,
    ...handlers,
  });

const signedOut = { "POST /auth/refresh": () => failure(401, "Your session has ended.") };

describe("signing in", () => {
  it("sends signed-out visitors to sign in, then back to the page they wanted", async () => {
    const calls = fakeApi({ ...signedOut, "POST /auth/login": () => session() });
    const { router, user } = open("/?tab=1");
    await user.type(await screen.findByLabelText("Email"), ana.email);
    await user.type(screen.getByLabelText("Password"), "correct horse battery");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: /^Good (morning|afternoon|evening), Ana Silva$/ })).toBeVisible();
    expect(router.state.location.search).toBe("?tab=1");
    expect(calls.find((c) => c.endpoint === "POST /auth/login")?.body).toEqual({ email: ana.email, password: "correct horse battery" });
  });

  it("shows why sign-in failed and keeps what was typed", async () => {
    fakeApi({
      ...signedOut,
      "POST /auth/login": () => failure(401, "Incorrect email or password."),
    });
    const { user } = open("/login");
    await user.type(await screen.findByLabelText("Email"), ana.email);
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(screen.getByLabelText("Email")).toHaveValue(ana.email);
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  it("asks for missing details without calling the server", async () => {
    const calls = fakeApi(signedOut);
    const { user } = open("/login");
    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter your email address.")).toBeVisible();
    expect(screen.getByLabelText("Email")).toBeInvalid();
    expect(calls.map((c) => c.endpoint)).toEqual(["POST /auth/refresh"]);
  });
});

it("shows the password on request, without sending the form", async () => {
  const calls = fakeApi(signedOut);
  const { user } = open("/login");
  const password = await screen.findByLabelText("Password");
  await user.type(password, "correct horse battery");
  expect(password).toHaveAttribute("type", "password");
  await user.click(screen.getByRole("button", { name: "Show password" }));
  expect(password).toHaveAttribute("type", "text");
  expect(password).toHaveValue("correct horse battery");
  await user.click(screen.getByRole("button", { name: "Hide password" }));
  expect(password).toHaveAttribute("type", "password");
  expect(calls.map((c) => c.endpoint)).toEqual(["POST /auth/refresh"]);
});

describe("registering", () => {
  async function fill(user: ReturnType<typeof userEvent.setup>, password: string) {
    await user.type(await screen.findByLabelText("Full name"), ana.full_name);
    await user.type(screen.getByLabelText("Email"), ana.email);
    await user.type(screen.getByLabelText("Password"), password);
    await user.click(screen.getByRole("button", { name: "Create account" }));
  }

  it("creates the account and opens the dashboard", async () => {
    fakeApi({ ...signedOut, "POST /auth/register": () => session() });
    const { user } = open("/register");
    await fill(user, "correct horse battery");
    expect(await screen.findByRole("heading", { name: /^Good (morning|afternoon|evening), Ana Silva$/ })).toBeVisible();
  });

  it("explains a short password", async () => {
    fakeApi(signedOut);
    const { user } = open("/register");
    await fill(user, "short");
    expect(await screen.findByText("Use at least 12 characters.")).toBeVisible();
  });

  it("shows server problems next to the right field", async () => {
    fakeApi({
      ...signedOut,
      "POST /auth/register": () => failure(409, "An account with this email already exists."),
    });
    const { user } = open("/register");
    await fill(user, "correct horse battery");
    expect(await screen.findByText("An account with this email already exists.")).toBeVisible();
    expect(screen.getByLabelText("Email")).toBeInvalid();
  });
});

describe("an existing session", () => {
  it("survives a page reload and skips the sign-in page", async () => {
    fakeApi({ "POST /auth/refresh": () => session() });
    const { router } = open("/login");
    expect(await screen.findByRole("heading", { name: /^Good (morning|afternoon|evening), Ana Silva$/ })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
  });

  it("ends when signing out", async () => {
    fakeApi({
      "POST /auth/refresh": () => session(),
      "POST /auth/logout": () => new Response(null, { status: 204 }),
    });
    const { user } = open("/");
    await user.click(await screen.findByRole("button", { name: "Your account" }));
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeVisible();
  });

  it("says so when signing out did not work", async () => {
    fakeApi({
      "POST /auth/refresh": () => session(),
      "POST /auth/logout": () => Promise.reject(new TypeError("offline")),
    });
    const { user } = open("/");
    await user.click(await screen.findByRole("button", { name: "Your account" }));
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("You are still signed in.");
  });
});

it("offers a retry when the server is down, instead of a sign-in form that cannot work", async () => {
  let up = false;
  fakeApi({
    "POST /auth/refresh": () => (up ? session() : new Response("", { status: 502 })),
  });
  const { user } = open("/");
  const retry = await screen.findByRole("button", { name: "Try again" });
  up = true;
  await user.click(retry);
  expect(await screen.findByRole("heading", { name: /^Good (morning|afternoon|evening), Ana Silva$/ })).toBeVisible();
});

it("shows a not-found page for unknown addresses", async () => {
  fakeApi(signedOut);
  open("/nope");
  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
});
