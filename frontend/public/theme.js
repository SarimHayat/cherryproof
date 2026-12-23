// Runs before the page is drawn, so a dark page never flashes white first. It is a file of its own
// because the site's security rules do not allow scripts written inside the page.
// The rest is in src/theme.ts, which saves the choice.
try {
  const choice = localStorage.getItem("theme");
  if (choice === "light" || choice === "dark") document.documentElement.dataset.theme = choice;
} catch {
  // The browser blocks storage: the page follows the device.
}
