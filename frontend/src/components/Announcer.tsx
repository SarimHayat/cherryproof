/**
 * Where screen readers hear what just happened, for changes that are only visible elsewhere on the
 * page. The page has one, and so does a panel that lies over it.
 */
export function Announcer() {
  return <p data-announcer aria-live="polite" className="sr-only" />;
}

export function announce(text: string) {
  // Behind an open panel the page is silent, so the panel's own region comes first.
  const region =
    document.querySelector("dialog[open] [data-announcer]") ??
    document.querySelector("[data-announcer]");
  // The same words a second time would not be read, so they get a space that nobody hears.
  if (region) region.textContent = region.textContent === text ? `${text}\u00a0` : text;
}
