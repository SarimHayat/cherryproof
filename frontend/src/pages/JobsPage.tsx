import { useState } from "react";
import { Link } from "react-router";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { Pages } from "@/components/Pages";
import { type JobSummary, useJobs } from "@/features/jobs/api";
import { StatusLabel } from "@/features/jobs/StatusLabel";
import { ReviewProgress } from "@/features/matching/ReviewProgress";

const SHOWN_SKILLS = 6;

export function JobsPage() {
  const [page, setPage] = useState(0);
  const jobs = useJobs(page);
  return (
    <>
      <title>Jobs | Cherryproof</title>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold tracking-tight">Jobs</h1>
        <ButtonLink to="/jobs/new">Add a job</ButtonLink>
      </div>
      {jobs.isPending && <Loading what="jobs" rows={4} />}
      {jobs.isError && <LoadFailed error={jobs.error} onRetry={jobs.refetch} />}
      {jobs.data?.total === 0 && (
        <p className="text-muted max-w-xl">
          No jobs yet. Add one by pasting its description, and Cherryproof lists what it asks for.
        </p>
      )}
      {jobs.data && jobs.data.total > 0 && (
        <>
          <ul className="sheet divide-line divide-y overflow-hidden">
            {jobs.data.items.map((job) => (
              <JobRow key={job.id} job={job} />
            ))}
          </ul>
          <Pages page={page} total={jobs.data.total} onChange={setPage} />
        </>
      )}
    </>
  );
}

function JobRow({ job }: { job: JobSummary }) {
  const more = job.required_skills.length - SHOWN_SKILLS;
  const waiting = job.status === "open" ? job.decisions.none : 0;
  return (
    <li className="hover:bg-panel relative grid grid-cols-[1fr_auto] items-center gap-x-8 gap-y-3 px-5 py-4 transition-colors md:grid-cols-[3fr_2fr_5rem_8.5rem]">
      <div className="min-w-0 max-md:col-span-2">
        <Link
          to={`/jobs/${job.id}`}
          className="text-lg font-semibold wrap-anywhere after:absolute after:inset-0"
        >
          {job.title}
        </Link>
        <p className="text-muted wrap-anywhere">
          {job.required_skills.slice(0, SHOWN_SKILLS).join(", ") || "No required skills"}
          {more > 0 && ` and ${more} more`}
        </p>
      </div>
      <div className="max-md:col-span-2">
        <ReviewProgress decisions={job.decisions} />
      </div>
      <p>
        <StatusLabel status={job.status} />
      </p>
      {waiting > 0 && (
        <p className="relative justify-self-end">
          <ButtonLink
            to={`/jobs/${job.id}/matches?list=none`}
            variant="outline"
            aria-label={`Review ${waiting} for ${job.title}`}
          >
            Review {waiting}
          </ButtonLink>
        </p>
      )}
    </li>
  );
}
