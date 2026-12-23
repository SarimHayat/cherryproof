import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { BarRows } from "./BarRows";

/** jsdom has no layout, and a chart without a size draws nothing. This one reports a size. */
class Sized implements ResizeObserver {
  constructor(private readonly report: ResizeObserverCallback) {}
  observe(target: Element) {
    const size = [{ inlineSize: 400, blockSize: 106 }];
    const contentRect = new DOMRect(0, 0, 400, 106);
    queueMicrotask(() =>
      this.report(
        [
          {
            target,
            contentRect,
            contentBoxSize: size,
            borderBoxSize: size,
            devicePixelContentBoxSize: size,
          },
        ],
        this,
      ),
    );
  }
  unobserve() {}
  disconnect() {}
}

afterEach(() => vi.unstubAllGlobals());

it("names a row even when its bar has no length", async () => {
  vi.stubGlobal("ResizeObserver", Sized);
  const points = [
    { label: "Analyst", value: 3, text: "3 applicants" },
    { label: "Nurse", value: 0, text: "0 applicants" },
  ];
  render(<BarRows title="Applicants per job" points={points} />, { wrapper: MemoryRouter });
  expect(await screen.findByText("Analyst")).toBeInTheDocument();
  expect(screen.getByText("Nurse")).toBeInTheDocument();
  expect(screen.getByText("0")).toBeInTheDocument();
});
