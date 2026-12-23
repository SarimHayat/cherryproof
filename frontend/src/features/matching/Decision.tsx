import { Alert } from "@/components/Alert";
import { Tag } from "@/components/Tag";
import { type Decision, useDecide } from "./api";
import { DECISIONS } from "./format";

const tones = { shortlist: "green", maybe: "amber", no: "grey" } as const;

export function DecisionTag({ decision }: { decision: Decision | null }) {
  return decision && <Tag tone={tones[decision]}>{DECISIONS[decision]}</Tag>;
}

const pressed = {
  shortlist: "aria-pressed:bg-action aria-pressed:text-on-action",
  maybe: "aria-pressed:bg-spark aria-pressed:text-on-spark",
  no: "aria-pressed:bg-ink aria-pressed:text-canvas",
};

interface DecisionButtonsProps {
  jobId: string;
  candidateId: string;
  name: string;
  decision: Decision | null;
  onDecided?: () => void;
}

/** Only a person decides. Pressing the chosen button again takes the decision back. */
export function DecisionButtons(props: DecisionButtonsProps) {
  const { jobId, candidateId, name, decision, onDecided } = props;
  const decide = useDecide(jobId, candidateId);
  const chosen = decide.isPending ? decide.variables : decision;
  return (
    <div className="space-y-3">
      <div
        role="group"
        aria-label={`Your decision about ${name}`}
        className="bg-raised grid max-w-sm grid-cols-3 gap-1 rounded-xl p-1"
      >
        {(Object.keys(DECISIONS) as Decision[]).map((choice) => (
          <button
            key={choice}
            type="button"
            aria-pressed={chosen === choice}
            disabled={decide.isPending}
            onClick={() =>
              decide.mutate(chosen === choice ? null : choice, { onSuccess: onDecided })
            }
            className={`tap bg-canvas enabled:hover:text-action rounded-lg font-semibold shadow-xs transition-[background-color,color,transform] enabled:active:scale-[0.98] ${pressed[choice]}`}
          >
            {DECISIONS[choice]}
          </button>
        ))}
      </div>
      {decide.isError && <Alert>{decide.error.message}</Alert>}
    </div>
  );
}
