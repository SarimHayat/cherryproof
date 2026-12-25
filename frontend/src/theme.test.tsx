import { act, screen, within } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import startScript from "../public/theme.js?raw";
import { fakeApi, session } from "@/test/fakeApi";
import { open } from "@/test/open";

const root = document.documentElement;
const sources = import.meta.glob<string>("./**/*.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
});

afterEach(() => {
  localStorage.clear();
  delete root.dataset.theme;
});

async function openSettings() {
  fakeApi({ "POST /auth/refresh": () => session() });
  const { user } = open("/settings");
  await screen.findByRole("heading", { name: "Appearance" });
  const inPage = within(screen.getByRole("main"));
  const inBar = within(screen.getByRole("banner"));
  return { user, inPage, inBar };
}

it("follows the device until someone chooses, and can go back to that", async () => {
  const { user, inPage } = await openSettings();
  expect(inPage.getByRole("radio", { name: "Same as my device" })).toBeChecked();
  expect(root).not.toHaveAttribute("data-theme");

  await user.click(inPage.getByRole("radio", { name: "Dark" }));
  expect(root).toHaveAttribute("data-theme", "dark");
  expect(localStorage.getItem("theme")).toBe("dark");

  await user.click(inPage.getByRole("radio", { name: "Light" }));
  expect(root).toHaveAttribute("data-theme", "light");
  expect(inPage.getByRole("radio", { name: "Light" })).toBeChecked();

  await user.click(inPage.getByRole("radio", { name: "Same as my device" }));
  expect(root).not.toHaveAttribute("data-theme");
  expect(localStorage.getItem("theme")).toBeNull();
});

// The button next to the search, and the row that a phone shows in the opened menu.
it.each([0, 1])("switches between light and dark along the top (%i)", async (place) => {
  const { user, inPage, inBar } = await openSettings();
  await user.click(inBar.getAllByRole("button", { name: "Switch to dark" })[place]!);
  expect(root).toHaveAttribute("data-theme", "dark");
  expect(inPage.getByRole("radio", { name: "Dark" })).toBeChecked();
  await user.click(inBar.getAllByRole("button", { name: "Switch to light" })[place]!);
  expect(root).toHaveAttribute("data-theme", "light");
  expect(localStorage.getItem("theme")).toBe("light");
});

it("has the settings in the account menu, and nothing about light or dark there", async () => {
  fakeApi({ "POST /auth/refresh": () => session() });
  const { user } = open("/settings/scoring");
  const account = await screen.findByRole("button", { name: "Your account" });
  const inBar = within(screen.getByRole("banner"));
  expect(inBar.queryByRole("link", { name: "Settings" })).not.toBeInTheDocument();

  await user.click(account);
  expect(inBar.queryByRole("radio")).not.toBeInTheDocument();
  await user.click(inBar.getByRole("link", { name: "Settings" }));
  expect(await screen.findByRole("heading", { name: "Appearance" })).toBeVisible();
  // Going there closed the menu.
  expect(inBar.queryByRole("link", { name: "Settings" })).not.toBeInTheDocument();
});

it("follows a choice made in another tab", async () => {
  const { inPage } = await openSettings();
  const other = (newValue: string | null) =>
    act(() => window.dispatchEvent(new StorageEvent("storage", { key: "theme", newValue })));
  other("dark");
  expect(inPage.getByRole("radio", { name: "Dark" })).toBeChecked();
  other(null);
  expect(inPage.getByRole("radio", { name: "Same as my device" })).toBeChecked();
});

it("uses the saved choice before the page is drawn, and ignores anything else", () => {
  const start = () => new Function(startScript)();
  localStorage.setItem("theme", "purple");
  start();
  expect(root).not.toHaveAttribute("data-theme");
  localStorage.setItem("theme", "dark");
  start();
  expect(root).toHaveAttribute("data-theme", "dark");
});

it("has no colours written into components, because those would not change in the dark", () => {
  const fixed = Object.entries(sources).flatMap(([file, text]) =>
    // Pictures of resume pages are white paper, so what is around them stays white.
    [...text.matchAll(/[a-z]+-(\[#\w+\]|white|black)\b/g)].map(([found]) => `${file} ${found}`),
  );
  expect(fixed).toEqual(["./pages/ResumePage.tsx bg-white"]);
});
