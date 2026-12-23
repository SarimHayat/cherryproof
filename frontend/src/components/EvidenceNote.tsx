import type { components } from "@/api/schema";

export type Evidence = components["schemas"]["Evidence"];

interface EvidenceNoteProps {
  evidence?: Evidence;
  value?: string | null;
  /** The line is shown once for several values, so only the label is needed here. */
  shownBelow?: boolean;
}

/** Shows the document text behind a value. */
export function EvidenceNote({ evidence, value, shownBelow }: EvidenceNoteProps) {
  if (!evidence) return null;
  // Repeating a line that is identical to the value above it would add nothing.
  const repeats = shownBelow || evidence.evidence === value;
  return (
    <>
      <CheckLabel evidence={evidence} />
      {evidence.evidence && !repeats && <Quote>{evidence.evidence}</Quote>}
    </>
  );
}

/** Words from the resume itself. */
export function Quote({ children }: { children: string }) {
  return (
    <blockquote className="text-muted mt-1.5 text-sm whitespace-pre-line wrap-anywhere">
      {children}
    </blockquote>
  );
}

export function CheckLabel({ evidence }: { evidence: Evidence }) {
  if (evidence.source === "edited") {
    return <span className="text-muted text-sm">Edited by you</span>;
  }
  if (evidence.confidence === "low") {
    return <span className="text-warning text-sm font-medium">Check this</span>;
  }
  return null;
}
