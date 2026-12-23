import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(cleanup);

// Loading a page for the first time can take more than the usual second on a busy computer.
configure({ asyncUtilTimeout: 10_000 });

// jsdom does not implement modal dialogs or scrolling, so tests get the part the app relies on.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true;
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.open = false;
};
window.scrollTo = () => {};
// Charts watch their size. Nothing has a size in jsdom, so tests read the tables instead.
window.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
