import { Link } from "react-router";
import { Avatar } from "@/components/Avatar";
import { Gauge } from "@/components/Gauge";
import { LoadFailed, Loading } from "@/components/Loading";
import type { Job } from "@/features/jobs/api";
import { Ask } from "./Ask";
import { COMPONENT_NAMES, COMPONENTS, type MatchDetail, useMatch } from "./api";
import { DecisionButtons } from "./Decision";
import { CONFIDENCE, formatYears, nameOf, partOf, percent, REASONS } from "./format";
import { Meter } from "./Meter";

interface MatchPanelProps {
  id: string;
  job: Job;
  /** Whether the keyboard decides and goes to the next person, and how to turn that on or off. */
  keys: boolean;
  onKeys: (on: boolean) => void;
  onDecided: () => void;
}

/** One person next to the ranking: what the job asks for, what their resume says, your decision. */
export function MatchPanel({ id, ...props }: MatchPanelProps) {
  const match = useMatch(id);
  if (match.isPending) return <Loading what="this person" rows={7} />;
  if (match.isError) return <LoadFailed error={match.error} onRetry={match.refetch} />;
  return <Person match={match.data} {...props} />;
}

interface PersonProps extends Omit<MatchPanelProps, "id"> {
  match: MatchDetail;
}

/**
 * The name and the decision stay in view while the rest scrolls between or below them: under the
 * name on a wide screen, at the bottom of the screen on a phone.
 */
function Person({ match, job, keys, onKeys, onDecided }: PersonProps) {
  const name = nameOf(match);
  return (
    <article className="settle sheet flex flex-col lg:min-h-0">
      <div className="flex shrink-0 items-center gap-4 px-5 pt-5 sm:px-6 sm:pt-6 compact:pt-4">
        <Avatar name={match.candidate_name} size="large" tone={match.decision} />
        <div className="min-w-0 grow">
          <h2 className="text-xl leading-tight font-semibold tracking-tight wrap-anywhere">
            {name}
          </h2>
          <p className="text-muted mt-0.5 wrap-anywhere">
            {match.latest_title ?? "No job title found"}
          </p>
        </div>
      </div>
      <div className="bg-canvas max-lg:border-line shrink-0 px-5 py-4 max-lg:sticky max-lg:bottom-0 max-lg:z-10 max-lg:order-last max-lg:rounded-b-[inherit] max-lg:border-t max-lg:py-3 sm:px-6 compact:py-3">
        <DecisionButtons
          key={match.candidate_id}
          jobId={match.job_id}
          candidateId={match.candidate_id}
          name={name}
          decision={match.decision}
          keys={keys}
          onDecided={onDecided}
        />
        <p className="text-muted mt-2 text-sm max-lg:hidden pointer-coarse:hidden">
          {keys ? "Keys: S, M or N to decide, ← → for the next person. " : "Keys are off. "}
          <button
            type="button"
            onClick={() => onKeys(!keys)}
            aria-label={keys ? "Turn off the keys" : "Turn on the keys"}
            className="text-action min-h-6 underline"
          >
            {keys ? "Turn off" : "Turn on"}
          </button>
        </p>
      </div>
      <div className="grow space-y-7 px-5 pt-2 pb-5 [scrollbar-color:transparent_transparent] [scrollbar-width:thin] hover:[scrollbar-color:var(--color-control)_transparent] sm:px-6 sm:pb-6 lg:overflow-y-auto compact:space-y-4 compact:pt-0">
        <Gauge share={match.score} className="compact:max-w-38">
          <p className="text-3xl font-medium tracking-tight compact:text-[1.4rem] compact:leading-6">
            {percent(match.score)}
          </p>
          <p className="text-muted text-sm">fit</p>
        </Gauge>
        <Asked match={match} job={job} />
        <section>
          <h3 className="mb-3 text-lg font-semibold">Where the score comes from</h3>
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
              {CONFIDENCE[match.confidence]}.{" "}
              {match.confidence_reasons.map((r) => REASONS[r]).join(" ")}
            </p>
          )}
          <p className="text-muted mt-3">The score is not a hiring recommendation.</p>
        </section>
        <p className="flex flex-wrap gap-x-5">
          <Link
            to={`/matches/${match.id}`}
            className="text-action tap inline-flex items-center underline"
          >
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
    </article>
  );
}

function Asked({ match, job }: { match: MatchDetail; job: Job }) {
  const education = job.requirements.filter((item) => item.kind === "education");
  const years = match.experience.checks;
  const skills = [...match.skills.checks].sort(
    (a, b) => Number(a.importance === "preferred") - Number(b.importance === "preferred"),
  );
  return (
    <section>
      <h3 className="mb-1 text-lg font-semibold">What the job asks for</h3>
      {years.length + skills.length + education.length === 0 && (
        <p className="text-muted">This job does not list any skills, years of experience or education.</p>
      )}
      <ul className="divide-line divide-y compact:*:py-2">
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
            {formatYears(check.relevant_years)} relevant, {formatYears(check.needed_years)} asked
            for
          </Ask>
        ))}
        {skills.map((check, index) => (
          <Ask
            key={`skill ${index}`}
            state={check.found ? "found" : "none"}
            title={check.requirement}
            preferred={check.importance === "preferred"}
            quote={Boolean(check.found && check.evidence)}
          >
            {check.found ? (check.evidence ?? `Found ${check.found}`) : "Not found in the resume"}
          </Ask>
        ))}
        {education.map((item) => (
          <Ask
            key={item.id}
            state="self"
            title={item.text}
            preferred={item.importance === "preferred"}
          >
            {match.degrees.length > 0
              ? `The resume shows ${match.degrees.join(", ")}.`
              : "No degree found in the resume."}{" "}
            Check this one yourself: a degree has no part of its own in the score.
          </Ask>
        ))}
      </ul>
    </section>
  );
}
