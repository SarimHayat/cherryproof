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
  await user.click(screen.getByRole("button", { name: "Your account" }));
  const inMenu = within(screen.getByRole("banner"));
  return { user, inPage, inMenu };
}

it("follows the device until someone chooses, and can go back to that", async () => {
  const { user, inPage, inMenu } = await openSettings();
  expect(inPage.getByRole("radio", { name: "Same as my device" })).toBeChecked();
  expect(root).not.toHaveAttribute("data-theme");

  await user.click(inPage.getByRole("radio", { name: "Dark" }));
  expect(root).toHaveAttribute("data-theme", "dark");
  expect(localStorage.getItem("theme")).toBe("dark");
  // The click on the page closed the account menu.
  expect(inMenu.queryByRole("radio")).not.toBeInTheDocument();
  await user.click(inMenu.getByRole("button", { name: "Your account" }));
  expect(inMenu.getByRole("radio", { name: "Dark" })).toBeChecked();

  await user.click(inMenu.getByRole("radio", { name: "Light" }));
  expect(root).toHaveAttribute("data-theme", "light");
  expect(inPage.getByRole("radio", { name: "Light" })).toBeChecked();

  await user.click(inPage.getByRole("radio", { name: "Same as my device" }));
  expect(root).not.toHaveAttribute("data-theme");
  expect(localStorage.getItem("theme")).toBeNull();
});

it("switches between light and dark with the button in the menu", async () => {
  const { user, inMenu } = await openSettings();
  await user.click(inMenu.getByRole("button", { name: "Switch to dark" }));
  expect(root).toHaveAttribute("data-theme", "dark");
  await user.click(inMenu.getByRole("button", { name: "Switch to light" }));
  expect(root).toHaveAttribute("data-theme", "light");
  expect(localStorage.getItem("theme")).toBe("light");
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
