import { useState } from "react";

const KEY = "review-keys";

function saved(): boolean {
  try {
    return localStorage.getItem(KEY) !== "off";
  } catch {
    return true;
  }
}

/**
 * Single letters can also be pressed by accident, or by software that turns speech into keys. So
 * they can be turned off, and this browser remembers that.
 */
export function useKeysSetting() {
  const [on, setOn] = useState(saved);
  function change(next: boolean) {
    setOn(next);
    try {
      if (next) localStorage.removeItem(KEY);
      else localStorage.setItem(KEY, "off");
    } catch {
      // The browser blocks storage: the choice lasts until the page is closed.
    }
  }
  return [on, change] as const;
}
