import { useRef, useState } from "react";
import { Alert } from "@/components/Alert";
import { announce } from "@/components/Announcer";
import { Button } from "@/components/Button";
import { CherryCheck } from "@/components/Cherry";
import { Tag } from "@/components/Tag";
import { useKeys } from "@/components/useKeys";
import { type Decision, useDecide } from "./api";
import { DECISIONS } from "./format";

const tones = { shortlist: "green", maybe: "amber", no: "grey" } as const;

export function DecisionTag({ decision }: { decision: Decision | null }) {
  return decision && <Tag tone={tones[decision]}>{DECISIONS[decision]}</Tag>;
}

const CHOICES = Object.keys(DECISIONS) as Decision[];
const KEYS: Record<Decision, string> = { shortlist: "s", maybe: "m", no: "n" };

const looks = {
  shortlist: "aria-pressed:bg-action aria-pressed:text-on-action",
  maybe: "aria-pressed:bg-spark aria-pressed:text-on-spark",
  no: "aria-pressed:bg-ink aria-pressed:text-canvas",
};

function inWords(decision: Decision | null, name: string): string {
  if (decision === null) return `Took back your decision about ${name}`;
  return decision === "shortlist" ? `Shortlisted ${name}` : `${name}: ${DECISIONS[decision]}`;
}

interface DecisionButtonsProps {
  jobId: string;
  candidateId: string;
  name: string;
  decision: Decision | null;
  /** The letters S, M and N decide too, wherever the focus is on the page. */
  keys?: boolean;
  /** Called when a choice is made, before it is saved. */
  onDecide?: () => void;
}

/** Only a person decides. Pressing the chosen button again takes the decision back. */
export function DecisionButtons(props: DecisionButtonsProps) {
  const { jobId, candidateId, name, decision, keys = false, onDecide } = props;
  const decide = useDecide(jobId, candidateId);
  const [leftBoard, setLeftBoard] = useState(false);
  const [justChosen, setJustChosen] = useState(false);
  const group = useRef<HTMLDivElement>(null);
  const chosen = decide.isPending ? decide.variables : decision;

  function save(next: Decision | null) {
    // Not "disabled" while saving, because that would take the focus away from the button.
    if (decide.isPending) return;
    setJustChosen(next === "shortlist");
    onDecide?.();
    const leaves = decision === "shortlist" && next !== "shortlist";
    decide.mutate(next, {
      onSuccess: () => {
        setLeftBoard(leaves);
        announce(inWords(next, name) + (leaves ? ". They left the hiring board." : ""));
      },
    });
  }
  // A letter only ever chooses. Pressing it twice by accident must not take a decision back.
  const choose = (choice: Decision) => () => {
    const visible = group.current?.checkVisibility?.() ?? true;
    if (visible && chosen !== choice) save(choice);
  };
  useKeys(Object.fromEntries(CHOICES.map((choice) => [KEYS[choice], choose(choice)])), keys);

  return (
    <div className="space-y-3">
      <div
        ref={group}
        role="group"
        aria-label={`Your decision about ${name}`}
        className="bg-panel grid grid-cols-3 gap-1 rounded-xl p-1"
      >
        {CHOICES.map((choice) => (
          <button
            key={choice}
            type="button"
            aria-pressed={chosen === choice}
            aria-disabled={decide.isPending || undefined}
            aria-keyshortcuts={keys ? KEYS[choice].toUpperCase() : undefined}
            onClick={() => save(chosen === choice ? null : choice)}
            className={`tap bg-canvas not-aria-pressed:hover:text-link rounded-lg font-semibold shadow-xs transition-[background-color,color,transform] active:scale-[0.98] ${looks[choice]}`}
          >
            {choice === "shortlist" && chosen === choice ? (
              <span className="relative inline-block max-sm:translate-x-2">
                <CherryCheck
                  draw={justChosen}
                  className="absolute top-1/2 right-full mr-1.5 h-4 -translate-y-1/2 max-sm:mr-1 max-sm:h-3.5"
                />
                {DECISIONS[choice]}
              </span>
            ) : (
              DECISIONS[choice]
            )}
          </button>
        ))}
      </div>
      {leftBoard && (
        <div className="flex items-center gap-2">
          <p className="grow text-sm wrap-anywhere">
            {name} left the hiring board. Their stage and notes are kept.
          </p>
          <Button
            variant="outline"
            onClick={() => {
              save("shortlist");
              // This button goes away, so the keyboard goes on from the choice it made.
              group.current?.querySelector("button")?.focus();
            }}
          >
            Undo
          </Button>
        </div>
      )}
      {decide.isError && <Alert>{decide.error.message}</Alert>}
    </div>
  );
}
