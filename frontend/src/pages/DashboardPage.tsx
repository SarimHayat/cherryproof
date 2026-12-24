import type { UseQueryResult } from "@tanstack/react-query";
import { lazy, type ReactNode, Suspense } from "react";
import { Link, useNavigate } from "react-router";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { useOverview } from "@/features/analytics/api";
import { useSession } from "@/features/auth/session";
import { useCandidates } from "@/features/candidates/api";
import { type JobSummary, useJobs } from "@/features/jobs/api";
import { useMatches } from "@/features/matching/api";
import { Standing } from "@/features/matching/Standing";

export function DashboardPage() {
  const { state } = useSession();
  const jobs = useJobs();
  const candidates = useCandidates();
  if (state.status !== "signed-in") return null;
  const open = jobs.data?.items.filter((job) => job.status === "open").slice(0, SHOWN_JOBS) ?? [];
  return (
    <>
      <title>Dashboard | Cherryproof</title>
      <h1 className="text-3xl font-bold tracking-tight text-balance wrap-anywhere">
        Welcome, {state.user.full_name}
      </h1>
      <div
        className={`grid items-start gap-6 ${open.length > 0 ? "xl:grid-cols-[minmax(0,1fr)_20rem]" : ""}`}
      >
        {open.length > 0 && (
          <section aria-labelledby="open-jobs" className="min-w-0 space-y-4">
            <h2 id="open-jobs" className="text-xl font-bold tracking-tight">
              Your open jobs
            </h2>
            {open.map((job) => (
              <OpenJob key={job.id} job={job} />
            ))}
          </section>
        )}
        <div
          className={`grid gap-6 md:grid-cols-2 ${open.length > 0 ? "xl:mt-11 xl:grid-cols-1" : ""}`}
        >
          <Panel
            list={candidates}
            what="candidates"
            one="candidate"
            emptyTitle="Add some resumes"
            emptyText="Cherryproof reads each one and builds a profile you can check and correct."
            emptyAction={<ButtonLink to="/resumes">Upload resumes</ButtonLink>}
            actions={
              <>
                <ButtonLink to="/resumes" variant="outline">
                  Upload resumes
                </ButtonLink>
                <ButtonLink to="/candidates" variant="outline">
                  See all
                </ButtonLink>
              </>
            }
          />
          <Panel
            list={jobs}
            what="jobs"
            one="job"
            emptyTitle="Add a job"
            emptyText="Paste a job description, and Cherryproof lists the skills and experience it asks for."
            emptyAction={<ButtonLink to="/jobs/new">Add a job</ButtonLink>}
            actions={
              <>
                <ButtonLink to="/jobs/new" variant="outline">
                  Add a job
                </ButtonLink>
                <ButtonLink to="/jobs" variant="outline">
                  See all
                </ButtonLink>
              </>
            }
          />
        </div>
      </div>
      <RecentNumbers />
    </>
  );
}

const SHOWN_JOBS = 3;
const EVERYONE = { decision: "", text: "", applicantsOnly: false } as const;

/** One open job: how many people still wait for a decision, and where everybody stands. */
function OpenJob({ job }: { job: JobSummary }) {
  const matches = useMatches(job.id, 0, EVERYONE);
  const navigate = useNavigate();
  const address = `/jobs/${job.id}/matches`;
  const { data } = matches;
  const waiting = data?.decisions.none ?? 0;
  return (
    // The space is kept while it loads, so that the rest of the page does not jump.
    <article className={`sheet overflow-hidden ${matches.isPending ? "min-h-36 sm:min-h-60" : ""}`}>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3 p-5 not-last:sm:pb-1">
        <div className="min-w-0">
          <h3 className="text-xl font-semibold wrap-anywhere">
            <Link to={address} className="hover:text-action underline-offset-4 hover:underline">
              {job.title}
            </Link>
          </h3>
          {matches.isPending && (
            <p role="status" className="text-muted mt-1">
              Loading people
            </p>
          )}
          {matches.isError && <p className="text-danger mt-1">{matches.error.message}</p>}
          {data && (
            <p className="text-muted mt-1">
              {data.total === 0
                ? "Nobody has been compared with this job yet."
                : waiting === data.total
                  ? "You have not decided about anyone yet."
                  : `${data.decisions.shortlist} on the shortlist, ${data.decisions.maybe} maybe, ${data.decisions.no} no`}
            </p>
          )}
        </div>
        {data && (
          <ButtonLink to={waiting > 0 ? `${address}?list=none` : address}>
            {waiting > 0
              ? `Review ${waiting} ${waiting === 1 ? "person" : "people"}`
              : data.total === 0
                ? "Match candidates"
                : "See matches"}
          </ButtonLink>
        )}
      </div>
      {data && data.total > 1 && (
        <Standing
          items={data.items}
          total={data.total}
          named={data.items[0]?.id}
          onOpen={(person) => navigate(`${address}?person=${person}`)}
        />
      )}
    </article>
  );
}

const DashboardCharts = lazy(() => import("@/features/analytics/DashboardCharts"));

/** Shown only when there is something to count. The panels above say how to get started. */
function RecentNumbers() {
  const overview = useOverview();
  if (!overview.data?.applications) return null;
  return (
    <section aria-labelledby="applications" className="space-y-5 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="applications" className="text-xl font-bold tracking-tight">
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
      <section className="sheet p-6">
        <h2 className="text-lg font-semibold">{emptyTitle}</h2>
        <p className="text-muted mt-2 mb-6">{emptyText}</p>
        {emptyAction}
      </section>
    );
  }
  return (
    <section className="sheet p-6">
      <h2 className="text-muted">
        <span className="text-ink block text-5xl font-bold tracking-tight">
          {total.toLocaleString("en")}
        </span>{" "}
        {total === 1 ? one : what}
      </h2>
      <div className="mt-5 flex flex-wrap gap-3">{actions}</div>
    </section>
  );
}
