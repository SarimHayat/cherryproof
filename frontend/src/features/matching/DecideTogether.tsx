import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { type Decision, useDecideTogether } from "./api";
import { DECISIONS } from "./format";

interface DecideTogetherProps {
  jobId: string;
  candidateIds: string[];
  /** Gets what happened, in words. */
  onDone: (result: string) => void;
}

const people = (count: number) => `${count} ${count === 1 ? "person" : "people"}`;

/** The same decision for everyone who is ticked in the ranking. */
export function DecideTogether({ jobId, candidateIds, onDone }: DecideTogetherProps) {
  const decide = useDecideTogether(jobId);

  function save(decision: Decision) {
    if (decide.isPending) return;
    decide.mutate(
      { decision, candidate_ids: candidateIds },
      {
        onSuccess: ({ off_the_shortlist: left }) => {
          const everyone = people(candidateIds.length);
          const done =
            decision === "shortlist"
              ? `Shortlisted ${everyone}.`
              : `${DECISIONS[decision]} for ${everyone}.`;
          onDone(
            left > 0
              ? `${done} ${people(left)} left the hiring board. Stages and notes are kept.`
              : done,
          );
        },
      },
    );
  }

  return (
    <>
      <div
        role="group"
        aria-label="Decide about everyone selected"
        className="flex gap-2 max-sm:order-1 max-sm:basis-full"
      >
        {(Object.keys(DECISIONS) as Decision[]).map((decision) => (
          <Button
            key={decision}
            variant="outline"
            className="max-sm:grow"
            aria-disabled={decide.isPending || undefined}
            onClick={() => save(decision)}
          >
            {DECISIONS[decision]}
          </Button>
        ))}
      </div>
      {decide.isError && (
        <div className="order-last basis-full">
          <Alert>{decide.error.message}</Alert>
        </div>
      )}
    </>
  );
}
