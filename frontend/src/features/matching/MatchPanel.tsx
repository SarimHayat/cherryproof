import { Link } from "react-router";
import { LoadFailed, Loading } from "@/components/Loading";
import { Ask } from "./Ask";
import { COMPONENT_NAMES, COMPONENTS, type MatchDetail, useMatch } from "./api";
import { DecisionButtons } from "./Decision";
import { CONFIDENCE, formatYears, nameOf, partOf, percent, REASONS } from "./format";
import { Meter } from "./Meter";

interface MatchPanelProps {
  id: string;
  onDecided: () => void;
}

/** One person next to the ranking: what the job asks for, what their resume says, your decision. */
export function MatchPanel({ id, onDecided }: MatchPanelProps) {
  const match = useMatch(id);
  if (match.isPending) return <Loading what="this person" />;
  if (match.isError) return <LoadFailed error={match.error} onRetry={match.refetch} />;
  return <Person match={match.data} onDecided={onDecided} />;
}

function Person({ match, onDecided }: { match: MatchDetail; onDecided: () => void }) {
  const name = nameOf(match);
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight wrap-anywhere">{name}</h2>
        <p className="text-muted mb-4 wrap-anywhere">
          {match.latest_title ?? "No job title found"}, {percent(match.score)} fit
        </p>
        <DecisionButtons
          key={match.candidate_id}
          jobId={match.job_id}
          candidateId={match.candidate_id}
          name={name}
          decision={match.decision}
          onDecided={onDecided}
        />
      </div>
      <Asked match={match} />
      <section>
        <h3 className="mb-2 font-semibold">Where the score comes from</h3>
        <dl className="grid grid-cols-[auto_1fr_auto] items-center gap-x-4 gap-y-1.5">
          {COMPONENT_NAMES.filter((part) => partOf(match, part).weight > 0).map((part) => (
            <div key={part} className="col-span-full grid grid-cols-subgrid items-center">
              <dt>{COMPONENTS[part].label}</dt>
              <dd className="contents">
                <Meter share={partOf(match, part).score ?? 0} />
                <span className="text-right tabular-nums">
                  {percent(partOf(match, part).score ?? 0)}
                </span>
              </dd>
            </div>
          ))}
        </dl>
        {match.confidence !== "high" && (
          <p className="text-muted mt-3">
            {CONFIDENCE[match.confidence]}. {match.confidence_reasons.map((r) => REASONS[r]).join(" ")}
          </p>
        )}
        <p className="text-muted mt-3">The score is not a hiring recommendation.</p>
      </section>
      <p className="flex flex-wrap gap-x-5">
        <Link to={`/matches/${match.id}`} className="text-action tap inline-flex items-center underline">
          Full explanation
        </Link>
        <Link
          to={`/candidates/${match.candidate_id}`}
          className="text-action tap inline-flex items-center underline"
        >
          Profile
        </Link>
      </p>
    </div>
  );
}

function Asked({ match }: { match: MatchDetail }) {
  const years = match.experience.checks;
  const skills = [...match.skills.checks].sort(
    (a, b) => Number(a.importance === "preferred") - Number(b.importance === "preferred"),
  );
  return (
    <section>
      <h3 className="mb-1 font-semibold">What the job asks for</h3>
      {years.length + skills.length === 0 && (
        <p className="text-muted">This job does not list any skills or years of experience.</p>
      )}
      <ul className="divide-line divide-y">
        {years.map((check, index) => (
          <Ask
            key={`years ${index}`}
            state={
              check.relevant_years >= check.needed_years
                ? "found"
                : check.relevant_years > 0
                  ? "part"
                  : "none"
            }
            title={check.requirement}
            preferred={check.importance === "preferred"}
          >
            {formatYears(check.relevant_years)} relevant, {formatYears(check.needed_years)} asked for
          </Ask>
        ))}
        {skills.map((check, index) => (
          <Ask
            key={`skill ${index}`}
            state={check.found ? "found" : "none"}
            title={check.requirement}
            preferred={check.importance === "preferred"}
          >
            {check.found ? (check.evidence ?? `Found ${check.found}`) : "Not found in the resume"}
          </Ask>
        ))}
      </ul>
    </section>
  );
}
