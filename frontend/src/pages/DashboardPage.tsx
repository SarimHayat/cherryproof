import type { UseQueryResult } from "@tanstack/react-query";
import { lazy, type ReactNode, Suspense } from "react";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { useOverview } from "@/features/analytics/api";
import { useSession } from "@/features/auth/session";
import { useCandidates } from "@/features/candidates/api";
import { useJobs } from "@/features/jobs/api";

export function DashboardPage() {
  const { state } = useSession();
  const jobs = useJobs();
  const candidates = useCandidates();
  if (state.status !== "signed-in") return null;
  return (
    <>
      <title>Dashboard | TalentMatch</title>
      <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere">
        Welcome, {state.user.full_name}
      </h1>
      <div className="grid max-w-4xl gap-6 md:grid-cols-2">
        <Panel
          list={jobs}
          what="jobs"
          one="job"
          emptyTitle="Add a job"
          emptyText="Paste a job description, and TalentMatch lists the skills and experience it asks for."
          emptyAction={<ButtonLink to="/jobs/new">Add a job</ButtonLink>}
          actions={
            <>
              <ButtonLink to="/jobs">See jobs</ButtonLink>
              <ButtonLink to="/jobs/new" variant="outline">
                Add a job
              </ButtonLink>
            </>
          }
        />
        <Panel
          list={candidates}
          what="candidates"
          one="candidate"
          emptyTitle="Add some resumes"
          emptyText="TalentMatch reads each one and builds a profile you can check and correct."
          emptyAction={<ButtonLink to="/resumes">Upload resumes</ButtonLink>}
          actions={
            <>
              <ButtonLink to="/candidates">See candidates</ButtonLink>
              <ButtonLink to="/resumes" variant="outline">
                Upload resumes
              </ButtonLink>
            </>
          }
        />
      </div>
      <RecentNumbers />
    </>
  );
}

const DashboardCharts = lazy(() => import("@/features/analytics/DashboardCharts"));

/** Shown only when there is something to count. The panels above say how to get started. */
function RecentNumbers() {
  const overview = useOverview();
  if (!overview.data?.applications) return null;
  return (
    <section aria-labelledby="applications" className="max-w-4xl space-y-5 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="applications" className="text-2xl font-semibold">
          Applications
        </h2>
        <ButtonLink to="/analytics" variant="outline">
          See all analytics
        </ButtonLink>
      </div>
      <Suspense fallback={<Loading what="charts" />}>
        <DashboardCharts data={overview.data} />
      </Suspense>
    </section>
  );
}

interface PanelProps {
  list: UseQueryResult<{ total: number }>;
  what: string;
  one: string;
  emptyTitle: string;
  emptyText: string;
  emptyAction: ReactNode;
  actions: ReactNode;
}

function Panel({ list, what, one, emptyTitle, emptyText, emptyAction, actions }: PanelProps) {
  if (list.isPending) return <Loading what={what} />;
  if (list.isError) return <LoadFailed error={list.error} onRetry={list.refetch} />;
  const { total } = list.data;
  if (total === 0) {
    return (
      <section className="border-line rounded-2xl border border-dashed p-6">
        <h2 className="text-xl font-semibold">{emptyTitle}</h2>
        <p className="text-muted mt-2 mb-6">{emptyText}</p>
        {emptyAction}
      </section>
    );
  }
  return (
    <section className="border-line bg-panel rounded-2xl border p-6">
      <h2 className="text-xl font-semibold">
        {total} {total === 1 ? one : what}
      </h2>
      <div className="mt-6 flex flex-wrap gap-3">{actions}</div>
    </section>
  );
}
