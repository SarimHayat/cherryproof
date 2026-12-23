import { useState } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Checkbox } from "@/components/Checkbox";
import { LoadFailed, Loading } from "@/components/Loading";
import { Pages } from "@/components/Pages";
import { SelectionBar } from "@/features/candidates/SelectionBar";
import { useSelection } from "@/features/candidates/selection";
import type { Job } from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";
import {
  COMPONENT_NAMES,
  COMPONENTS,
  type MatchList,
  type MatchSummary,
  useMatches,
  useRunMatching,
} from "@/features/matching/api";
import { CONFIDENCE, nameOf, partOf, percent } from "@/features/matching/format";
import { Meter } from "@/features/matching/Meter";

export function MatchesPage() {
  return <JobLoader>{(job) => <Matches job={job} />}</JobLoader>;
}

function Matches({ job }: { job: Job }) {
  const [page, setPage] = useState(0);
  const [applicantsOnly, setApplicantsOnly] = useState(false);
  const matches = useMatches(job.id, page, applicantsOnly);
  const selection = useSelection();
  return (
    <>
      <title>{`Matches for ${job.title} | TalentMatch`}</title>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-3xl font-semibold tracking-tight wrap-anywhere">
            Matches for {job.title}
          </h1>
          <p className="text-muted mt-1 max-w-2xl">
            Scores show how relevant each resume is to this job description. They are not hiring
            recommendations, and nobody is rejected.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <ButtonLink to={`/jobs/${job.id}`} variant="outline">
            See job
          </ButtonLink>
          <ButtonLink to="/settings/scoring" variant="outline">
            Scoring weights
          </ButtonLink>
        </div>
      </div>
      {matches.isPending && <Loading what="matches" />}
      {matches.isError && <LoadFailed error={matches.error} onRetry={matches.refetch} />}
      {matches.data && (
        <>
          <RunPanel job={job} list={matches.data} onDone={() => setPage(0)} />
          {matches.data.applicants > 0 && (
            <Checkbox
              checked={applicantsOnly}
              onChange={(event) => {
                setApplicantsOnly(event.target.checked);
                setPage(0);
              }}
            >
              Show only the {matches.data.applicants}{" "}
              {matches.data.applicants === 1 ? "candidate" : "candidates"} who applied
            </Checkbox>
          )}
          {applicantsOnly && matches.data.total === 0 && (
            <p className="text-muted">None of the applicants have a score yet.</p>
          )}
          {matches.data.total > 0 && (
            <>
              <ol className="border-line divide-line divide-y rounded-2xl border">
                {matches.data.items.map((match) => (
                  <MatchRow
                    key={match.id}
                    match={match}
                    selected={selection.has(match.candidate_id)}
                    onSelect={() => selection.toggle(match.candidate_id)}
                  />
                ))}
              </ol>
              <Pages page={page} total={matches.data.total} onChange={setPage} />
            </>
          )}
          <SelectionBar selection={selection} jobId={job.id} />
        </>
      )}
    </>
  );
}

function RunPanel({ job, list, onDone }: { job: Job; list: MatchList; onDone: () => void }) {
  const run = useRunMatching(job.id);
  if (list.candidates === 0) {
    return (
      <section className="border-line max-w-xl rounded-2xl border border-dashed p-6">
        <h2 className="text-xl font-semibold">Add some resumes first</h2>
        <p className="text-muted mt-2 mb-6">
          TalentMatch compares the candidates it has read with this job.
        </p>
        <ButtonLink to="/resumes">Upload resumes</ButtonLink>
      </section>
    );
  }
  if (list.to_score === 0) return null;
  const people = `${list.to_score} ${list.to_score === 1 ? "candidate" : "candidates"}`;
  const first = list.total === 0;
  if (job.status !== "open") {
    return (
      <section className="border-line max-w-2xl rounded-2xl border border-dashed p-6">
        <p>
          {job.status === "draft"
            ? "Check the requirements and open this job, then you can match candidates."
            : `This job is closed. Reopen it to score ${people}.`}
        </p>
        <ButtonLink to={`/jobs/${job.id}`} className="mt-4">
          {job.status === "draft" ? "Check requirements" : "See job"}
        </ButtonLink>
      </section>
    );
  }
  return (
    <section className="border-line space-y-4 rounded-2xl border border-dashed p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-xl">
          {first
            ? `${people} ready to compare with this job.`
            : `${people} not scored yet, or changed since the last score.`}
        </p>
        <Button busy={run.isPending} onClick={() => run.mutate(undefined, { onSuccess: onDone })}>
          {first ? "Match candidates" : "Update scores"}
        </Button>
      </div>
      {run.isPending && (
        <p role="status" className="text-muted">
          Comparing resumes. The first time after starting TalentMatch can take up to a minute.
        </p>
      )}
      {run.isError && <Alert>{run.error.message}</Alert>}
    </section>
  );
}

interface MatchRowProps {
  match: MatchSummary;
  selected: boolean;
  onSelect: () => void;
}

function MatchRow({ match, selected, onSelect }: MatchRowProps) {
  return (
    <li className="hover:bg-panel relative grid grid-cols-[auto_1fr] gap-x-4 gap-y-3 p-4 md:grid-cols-[auto_2fr_7rem_3fr] md:gap-x-8">
      <Checkbox
        className="relative z-10 row-span-3 self-start md:row-span-1"
        aria-label={`Select ${nameOf(match)}`}
        checked={selected}
        onChange={onSelect}
      />
      <div className="min-w-0">
        <Link
          to={`/matches/${match.id}`}
          className="text-lg font-semibold wrap-anywhere after:absolute after:inset-0"
        >
          {nameOf(match)}
        </Link>
        <p className="text-muted wrap-anywhere">{match.latest_title ?? "No job title found"}</p>
        {match.applied && <p className="text-job text-sm font-medium">Applied for this job</p>}
        {match.is_outdated && <p className="text-warning text-sm font-medium">Out of date</p>}
      </div>
      <div>
        <p className="mb-1.5 text-2xl font-semibold">{percent(match.score)}</p>
        <Meter share={match.score} />
      </div>
      <div className="text-muted text-sm">
        <ul className="flex flex-wrap gap-x-5 gap-y-1">
          {COMPONENT_NAMES.filter((name) => partOf(match, name).weight > 0).map((name) => (
            <li key={name}>
              {COMPONENTS[name].label}{" "}
              <span className="text-ink font-medium">{percent(partOf(match, name).score ?? 0)}</span>
            </li>
          ))}
        </ul>
        {match.required_skills > 0 && (
          <p className="mt-1">
            {match.required_skills_found} of {match.required_skills} required skills found
          </p>
        )}
        {match.confidence !== "high" && <p className="mt-1">{CONFIDENCE[match.confidence]}</p>}
      </div>
    </li>
  );
}
