import { use, useState } from "react";
import type { components } from "@/api/schema";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { ButtonLink } from "./ButtonLink";
import { type Checking, CheckingContext } from "./checking";
import { Dialog } from "./Dialog";

export type Evidence = components["schemas"]["Evidence"];

interface Checked {
  evidence: Evidence;
  /** The id of the entry, or the name of a contact detail. */
  entry: string;
  /** The detail in words, so that the question can name it. */
  what: string;
}

interface EvidenceNoteProps extends Omit<Checked, "evidence"> {
  evidence?: Evidence;
  value?: string | null;
  /** The line is shown once for several values, so only the label is needed here. */
  shownBelow?: boolean;
}

/** Shows the document text behind a value that was unsure. The others only repeat the page. */
export function EvidenceNote({ evidence, value, shownBelow, ...about }: EvidenceNoteProps) {
  if (!evidence) return null;
  // Repeating a line that is identical to the value above it would add nothing.
  const repeats = shownBelow || evidence.evidence === value;
  const unsure = isUnsure(evidence);
  return (
    <>
      <CheckLabel evidence={evidence} {...about} />
      {unsure && evidence.evidence && !repeats && <Quote>{evidence.evidence}</Quote>}
    </>
  );
}

/** Whether someone still has to check it. */
export function isUnsure({ source, confidence }: Evidence): boolean {
  return source !== "edited" && confidence === "low";
}

/** Words from the resume itself. */
export function Quote({ children }: { children: string }) {
  return (
    <blockquote className="text-muted mt-1.5 text-sm whitespace-pre-line wrap-anywhere">
      {children}
    </blockquote>
  );
}

// Outside the component, so that it gets the focus once and not with every change.
const focus = (element: HTMLElement | null) => element?.focus();

/** Says when a detail was edited, or when it was unsure and still has to be checked. */
export function CheckLabel({ evidence, ...about }: Checked) {
  const checking = use(CheckingContext);
  const [asking, setAsking] = useState(false);
  const [right, setRight] = useState(false);
  if (evidence.source === "edited") {
    return <span className="text-muted text-sm">Edited by you</span>;
  }
  if (!isUnsure(evidence)) {
    // Takes the place of the button that was pressed, so the keyboard goes on from here.
    return right ? (
      <span ref={focus} tabIndex={-1} className="text-found text-sm outline-none">
        Checked
      </span>
    ) : null;
  }
  if (!checking) return <span className="text-warning text-sm font-medium">Check this</span>;
  return (
    <>
      <button
        type="button"
        aria-label={`Check this: ${about.what}`}
        onClick={() => {
          checking.confirm.reset();
          setAsking(true);
        }}
        className="text-warning decoration-warning/50 hover:decoration-warning text-sm font-medium underline underline-offset-4 pointer-coarse:-my-2.5 pointer-coarse:min-h-11"
      >
        Check this
      </button>
      {asking && (
        <CheckDialog
          evidence={evidence}
          {...about}
          checking={checking}
          onRight={() => setRight(true)}
          onClose={() => setAsking(false)}
        />
      )}
    </>
  );
}

interface CheckDialogProps extends Checked {
  checking: Checking;
  onRight: () => void;
  onClose: () => void;
}

function CheckDialog({ evidence, entry, what, checking, onRight, onClose }: CheckDialogProps) {
  const { confirm, source, editTo } = checking;
  return (
    <Dialog title="Was this read correctly?" busy={confirm.isPending} onClose={onClose}>
      <div className="mt-3 space-y-4">
        <p className="text-lg wrap-anywhere">{what}</p>
        {evidence.evidence && (
          <div>
            <p className="text-muted mb-1.5 text-sm">In the {source}</p>
            <blockquote className="bg-panel max-h-60 overflow-y-auto rounded-lg px-3 py-2 whitespace-pre-line wrap-anywhere">
              {evidence.evidence}
            </blockquote>
          </div>
        )}
        <p className="text-muted">
          Cherryproof was not sure about this one. Many of these in one {source} also make a score
          less certain.
        </p>
        {confirm.error && <Alert>{confirm.error.message}</Alert>}
      </div>
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="quiet" onClick={onClose} disabled={confirm.isPending}>
          Cancel
        </Button>
        <ButtonLink variant="outline" to={editTo}>
          Correct it
        </ButtonLink>
        <Button
          busy={confirm.isPending}
          onClick={() =>
            confirm.mutate(entry, {
              onSuccess: () => {
                onRight();
                onClose();
              },
            })
          }
        >
          This is right
        </Button>
      </div>
    </Dialog>
  );
}
