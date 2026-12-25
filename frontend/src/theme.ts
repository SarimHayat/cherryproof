import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark" | "device";

const KEY = "theme";
const listeners = new Set<() => void>();

// The page itself holds the choice. public/theme.js puts a saved one there before the first
// drawing, and the colours in styles/index.css follow it.
function current(): Theme {
  const { theme } = document.documentElement.dataset;
  return theme === "light" || theme === "dark" ? theme : "device";
}

function show(theme: string | null) {
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
  listeners.forEach((listener) => listener());
}

export function chooseTheme(theme: Theme) {
  show(theme);
  try {
    if (theme === "device") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, theme);
  } catch {
    // The browser blocks storage: the choice lasts until the page is closed.
  }
}

// A choice made in another tab. The key is null when everything was cleared.
function fromOtherTab(event: StorageEvent) {
  if (event.key === KEY || event.key === null) show(event.newValue);
}

function subscribe(listener: () => void) {
  if (!listeners.size) window.addEventListener("storage", fromOtherTab);
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (!listeners.size) window.removeEventListener("storage", fromOtherTab);
  };
}

export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, current);
}

const deviceIsDark = () => window.matchMedia?.("(prefers-color-scheme: dark)");

function subscribeToDevice(listener: () => void) {
  const query = deviceIsDark();
  query?.addEventListener("change", listener);
  return () => query?.removeEventListener("change", listener);
}

/** What is on the screen now, whoever chose it. */
export function useIsDark(): boolean {
  const theme = useTheme();
  const device = useSyncExternalStore(subscribeToDevice, () => deviceIsDark()?.matches ?? false);
  return theme === "device" ? device : theme === "dark";
}
