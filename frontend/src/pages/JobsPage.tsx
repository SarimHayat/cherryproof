import { useState } from "react";
import { Link } from "react-router";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { Pages } from "@/components/Pages";
import { type JobSummary, useJobs } from "@/features/jobs/api";
import { StatusLabel } from "@/features/jobs/StatusLabel";

const SHOWN_SKILLS = 6;

export function JobsPage() {
  const [page, setPage] = useState(0);
  const jobs = useJobs(page);
  return (
    <>
      <title>Jobs | Symbolon</title>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold tracking-tight">Jobs</h1>
        <ButtonLink to="/jobs/new">Add a job</ButtonLink>
      </div>
      {jobs.isPending && <Loading what="jobs" />}
      {jobs.isError && <LoadFailed error={jobs.error} onRetry={jobs.refetch} />}
      {jobs.data?.total === 0 && (
        <p className="text-muted max-w-xl">
          No jobs yet. Add one by pasting its description, and Symbolon lists what it asks for.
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
  return (
    <li className="hover:bg-panel relative grid gap-x-6 gap-y-1 px-5 py-4 transition-colors md:grid-cols-[2fr_3fr_6rem] md:items-center">
      <Link
        to={`/jobs/${job.id}`}
        className="min-w-0 text-lg font-semibold wrap-anywhere after:absolute after:inset-0"
      >
        {job.title}
      </Link>
      <p className="text-muted wrap-anywhere">
        {job.required_skills.slice(0, SHOWN_SKILLS).join(", ") || "No required skills"}
        {more > 0 && ` and ${more} more`}
      </p>
      <p className="md:text-right">
        <StatusLabel status={job.status} />
      </p>
    </li>
  );
}
