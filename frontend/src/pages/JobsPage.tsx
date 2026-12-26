import { ArrowUpRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { ButtonLink } from "@/components/ButtonLink";
import { EmptyPage, JobDrawing } from "@/components/EmptyPage";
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
        <h1 className="text-2xl font-semibold tracking-tight">Jobs</h1>
        {jobs.data?.total !== 0 && <ButtonLink to="/jobs/new">Add a job</ButtonLink>}
      </div>
      {jobs.isPending && <Loading what="jobs" rows={4} />}
      {jobs.isError && <LoadFailed error={jobs.error} onRetry={jobs.refetch} />}
      {jobs.data?.total === 0 && (
        <EmptyPage
          title="Add your first job"
          drawing={<JobDrawing />}
          action={<ButtonLink to="/jobs/new">Add a job</ButtonLink>}
        >
          Paste its description, and Cherryproof lists what it asks for.
        </EmptyPage>
      )}
      {jobs.data && jobs.data.total > 0 && (
        <>
          <ul className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3 compact:gap-3">
            {jobs.data.items.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </ul>
          <Pages page={page} total={jobs.data.total} onChange={setPage} />
        </>
      )}
    </>
  );
}

function JobCard({ job }: { job: JobSummary }) {
  const more = job.required_skills.length - SHOWN_SKILLS;
  const waiting = job.status === "open" ? job.decisions.none : 0;
  return (
    <li className="sheet hover:border-leaf/60 group relative flex min-w-0 flex-col p-5 transition-colors sm:p-6 compact:px-4.5 compact:py-4">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Link
            to={`/jobs/${job.id}`}
            className="text-lg font-semibold wrap-anywhere after:absolute after:inset-0 after:rounded-[1.25rem]"
          >
            {job.title}
          </Link>
          <p className="mt-1.5">
            <StatusLabel status={job.status} />
          </p>
        </div>
        <span
          aria-hidden
          className="round-button border-line group-hover:border-action group-hover:bg-action group-hover:text-on-action border"
        >
          <ArrowUpRight className="size-4.5" />
        </span>
      </div>
      <p className="text-muted mt-4 mb-5 text-sm wrap-anywhere">
        {job.required_skills.slice(0, SHOWN_SKILLS).join(", ") || "No required skills"}
        {more > 0 && ` and ${more} more`}
      </p>
      <div className="mt-auto">
        <ReviewProgress decisions={job.decisions} />
      </div>
      {(waiting > 0 || job.decisions.shortlist > 0) && (
        <div className="mt-5 flex flex-wrap gap-2.5">
          {waiting > 0 && (
            <ButtonLink
              to={`/jobs/${job.id}/matches?list=none`}
              variant="outline"
              aria-label={`Review ${waiting} for ${job.title}`}
              className="relative grow"
            >
              Review {waiting} {waiting === 1 ? "person" : "people"}
            </ButtonLink>
          )}
          {job.decisions.shortlist > 0 && (
            <ButtonLink
              to={`/jobs/${job.id}/hiring`}
              variant="outline"
              aria-label={`Hiring board for ${job.title}`}
              className="relative grow"
            >
              Hiring board
            </ButtonLink>
          )}
        </div>
      )}
    </li>
  );
}
