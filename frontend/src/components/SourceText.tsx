import { type ReactNode, useState } from "react";
import { Lines } from "./Lines";

interface BesideSourceProps {
  /** What the text is, such as "Job description". */
  title: string;
  text?: string | null;
  children: ReactNode;
}

/**
 * A form next to the text it was filled in from, so that both can be compared. On a small screen
 * the text is folded away above the form.
 */
export function BesideSource({ title, text, children }: BesideSourceProps) {
  const [open, setOpen] = useState(() => Boolean(window.matchMedia?.("(width >= 64rem)").matches));
  if (!text) return children;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,48rem)_minmax(20rem,1fr)]">
      <details
        open={open}
        onToggle={(event) => setOpen(event.currentTarget.open)}
        className="sheet min-w-0 lg:sticky lg:top-4 lg:order-last"
      >
        <summary className="tap flex cursor-pointer items-center justify-between gap-3 px-5 py-3 text-lg font-semibold sm:px-6">
          {title}
          <span className="text-action text-base font-medium underline">
            {open ? "Hide" : "Show"}
          </span>
        </summary>
        <div
          role="region"
          aria-label={title}
          tabIndex={0}
          className="max-h-[50dvh] overflow-y-auto px-5 pb-5 focus-visible:-outline-offset-2 sm:px-6 lg:max-h-[calc(100dvh-7rem)]"
        >
          <Lines text={text} className="text-muted" />
        </div>
      </details>
      {children}
    </div>
  );
}
