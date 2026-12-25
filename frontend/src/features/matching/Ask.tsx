import { Check, CircleAlert, CircleHelp, Minus } from "lucide-react";
import type { ReactNode } from "react";

const states = {
  found: { icon: Check, label: "Found", colour: "text-found" },
  part: { icon: CircleAlert, label: "Partly", colour: "text-warning" },
  self: { icon: CircleHelp, label: "Check this yourself", colour: "text-muted" },
  none: { icon: Minus, label: "Not found", colour: "text-control" },
};

interface AskProps {
  state: keyof typeof states;
  title: string;
  preferred?: boolean;
  /** Marks the text as the person's own words from the resume. */
  quote?: boolean;
  children: ReactNode;
}

/** One thing a job asks for, and what the resume says about it. */
export function Ask({ state, title, preferred = false, quote = false, children }: AskProps) {
  const { icon: Icon, label, colour } = states[state];
  return (
    <li className="flex gap-3 py-3">
      <Icon role="img" aria-label={label} className={`mt-0.5 size-4.5 shrink-0 ${colour}`} />
      <div className="min-w-0 grow">
        <p className="wrap-anywhere">
          <span className="font-semibold">{title}</span>
          {preferred && <span className="text-muted"> preferred</span>}
        </p>
        {quote ? (
          <blockquote className="bg-panel mt-1.5 rounded-lg px-3 py-2 wrap-anywhere">
            {children}
          </blockquote>
        ) : (
          <p className="text-muted wrap-anywhere">{children}</p>
        )}
      </div>
    </li>
  );
}
