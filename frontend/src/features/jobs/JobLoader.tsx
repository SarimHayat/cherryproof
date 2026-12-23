import type { ReactNode } from "react";
import { useParams } from "react-router";
import { ApiError } from "@/api/client";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { type Job, useJob } from "./api";

/** Loads the job named in the address, and explains it when that is not possible. */
export function JobLoader({ children }: { children: (job: Job) => ReactNode }) {
  const { id = "" } = useParams();
  const job = useJob(id);
  if (job.isPending) return <Loading what="the job" />;
  if (job.isError) {
    if (job.error instanceof ApiError && [404, 422].includes(job.error.status)) {
      return (
        <div className="space-y-4">
          <title>Job not found | TalentMatch</title>
          <h1 className="text-3xl font-semibold tracking-tight">Job not found</h1>
          <p className="text-muted">This job may have been deleted.</p>
          <ButtonLink to="/jobs" variant="outline">
            See all jobs
          </ButtonLink>
        </div>
      );
    }
    return <LoadFailed error={job.error} onRetry={job.refetch} />;
  }
  return children(job.data);
}
