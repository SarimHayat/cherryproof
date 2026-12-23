import type { components } from "@/api/schema";

export type Evidence = components["schemas"]["Evidence"];

interface EvidenceNoteProps {
  evidence?: Evidence;
  value?: string | null;
}

/** Shows the document text behind a value. */
export function EvidenceNote({ evidence, value }: EvidenceNoteProps) {
  if (!evidence) return null;
  // Repeating a line that is identical to the value above it would add nothing.
  const quote = evidence.evidence && evidence.evidence !== value ? evidence.evidence : null;
  return (
    <>
      <CheckLabel evidence={evidence} />
      {quote && (
        <blockquote className="text-muted mt-1 text-sm whitespace-pre-line wrap-anywhere">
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
