import { useState } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { LoadFailed, Loading } from "@/components/Loading";
import { Section } from "@/components/Section";
import { formatDay } from "@/features/candidates/format";
import { STAGES } from "@/features/hiring/stages";
import { percent } from "@/features/matching/format";
import { DecisionTag } from "@/features/matching/Decision";
import { Meter } from "@/features/matching/Meter";
import { AddToJob } from "./AddToJob";
import { type CandidateJob, useCandidateJobs, useRemoveApplicant } from "./api";

/** The jobs someone applied for or was compared with, and how their scores changed. */
export function CandidateJobs({ id }: { id: string }) {
  const jobs = useCandidateJobs(id);
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState("");
  return (
    <Section card title="Jobs">
      {jobs.isPending && <Loading what="jobs" />}
      {jobs.isError && <LoadFailed error={jobs.error} onRetry={jobs.refetch} />}
      {jobs.data?.length === 0 && (
        <p className="text-muted">Not added to a job or compared with one yet.</p>
      )}
      <ul className="space-y-7">
        {jobs.data?.map((job) => (
          <JobEntry key={job.job_id} job={job} candidateId={id} />
        ))}
      </ul>
      <Button variant="outline" className="mt-5" onClick={() => setAdding(true)}>
        Add to a job
      </Button>
      <p role="status" className="text-found mt-3 font-medium empty:hidden">
        {message}
      </p>
      {adding && (
        <AddToJob
          candidateIds={[id]}
          onClose={() => setAdding(false)}
          onDone={(result) => {
            setAdding(false);
            setMessage(result);
          }}
        />
      )}
    </Section>
  );
}

function JobEntry({ job, candidateId }: { job: CandidateJob; candidateId: string }) {
  const remove = useRemoveApplicant(candidateId);
  const [newest, ...earlier] = job.scores;
  return (
    <li>
      <h3 className="font-semibold wrap-anywhere">
        <Link to={`/jobs/${job.job_id}`} className="hover:underline">
          {job.job_title}
        </Link>{" "}
        <DecisionTag decision={job.decision} />
      </h3>
      {job.stage && (
        <p>
          On the hiring board:{" "}
          <Link
            to={`/jobs/${job.job_id}/hiring?person=${candidateId}`}
            className="text-action underline"
          >
            {STAGES[job.stage]}
          </Link>
        </p>
      )}
      <div className="flex flex-wrap items-center gap-x-4">
        <p className="text-muted">
          {job.applied_on ? `Applied on ${formatDay(job.applied_on)}` : "Did not apply"}
        </p>
        {job.applied_on && (
          <Button
            variant="quiet"
            busy={remove.isPending}
            onClick={() => remove.mutate(job.job_id)}
            aria-label={`Remove from ${job.job_title}`}
          >
            Remove
          </Button>
        )}
      </div>
      {remove.isError && <Alert>{remove.error.message}</Alert>}
      {newest ? (
        <div className="mt-1 max-w-md">
          <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-x-4">
            <Link to={`/matches/${newest.id}`} className="text-action underline">
              {percent(newest.score)} relevant
            </Link>
            <span className="text-muted text-sm">
              Scored on {formatDay(newest.created_at)}
              {job.is_outdated && <span className="text-warning">, out of date</span>}
            </span>
          </div>
          <Meter share={newest.score} />
          {earlier.length > 0 && (
            <details className="mt-2">
              <summary className="text-muted inline-flex tap cursor-pointer items-center text-sm">
                {earlier.length} earlier {earlier.length === 1 ? "score" : "scores"}
              </summary>
              <ul className="space-y-1">
                {earlier.map((score) => (
                  <li key={score.id} className="flex justify-between gap-4 text-sm">
                    <Link to={`/matches/${score.id}`} className="underline">
                      {percent(score.score)} relevant
                    </Link>
                    <span className="text-muted">{formatDay(score.created_at)}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      ) : (
        <p className="text-muted">
          {job.job_status === "draft" ? (
            "No score, because this job is still a draft."
          ) : (
            <>
              No score yet.{" "}
              <Link to={`/jobs/${job.job_id}/matches`} className="text-ink underline">
                Open the ranking
              </Link>
            </>
          )}
        </p>
      )}
    </li>
  );
}
