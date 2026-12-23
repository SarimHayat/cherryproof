import type { Evidence } from "./api";

/** Shows the resume text behind a value. Violet always marks what the resume says. */
export function EvidenceNote({ evidence, value }: { evidence?: Evidence; value?: string | null }) {
  if (!evidence) return null;
  // Repeating a line that is identical to the value above it would add nothing.
  const quote = evidence.evidence && evidence.evidence !== value ? evidence.evidence : null;
  return (
    <>
      <CheckLabel evidence={evidence} />
      {quote && (
        <blockquote className="border-candidate/60 text-muted mt-1.5 border-l-2 pl-3 text-sm whitespace-pre-line wrap-anywhere">
          {quote}
        </blockquote>
      )}
    </>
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
