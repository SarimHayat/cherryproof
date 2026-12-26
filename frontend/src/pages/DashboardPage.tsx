import { BriefcaseBusiness, ListChecks, Star, Users } from "lucide-react";
import { lazy, type ReactNode, Suspense, useState } from "react";
import { Link } from "react-router";
import { Avatar } from "@/components/Avatar";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { RoundLink } from "@/components/RoundLink";
import { StatTile, StatTiles } from "@/components/StatTile";
import { HALF, useMatchingOverview } from "@/features/analytics/api";
import { useSession } from "@/features/auth/session";
import { useCandidates } from "@/features/candidates/api";
import { useAgenda } from "@/features/hiring/api";
import { Today } from "@/features/hiring/Today";
import { type JobSummary, useJobs } from "@/features/jobs/api";
import { type MatchList, type MatchSummary, useMatches } from "@/features/matching/api";
import { nameOf, percent } from "@/features/matching/format";

const ScoreColumns = lazy(() => import("@/features/analytics/ScoreColumns"));

function greeting(hour = new Date().getHours()): string {
  if (hour >= 5 && hour < 12) return "Good morning";
  return hour >= 12 && hour < 18 ? "Good afternoon" : "Good evening";
}

export function DashboardPage() {
  const { state } = useSession();
  const jobs = useJobs();
  const candidates = useCandidates();
  const agenda = useAgenda();
  const [picked, setPicked] = useState<string>();
  if (state.status !== "signed-in") return null;

  const open = jobs.data?.items.filter((job) => job.status === "open") ?? [];
  // The job someone picked, or else the first one where people still wait for a decision.
  const job =
    open.find(({ id }) => id === picked) ??
    open.find(({ decisions }) => decisions.none > 0) ??
    open[0];
  const failed = [jobs, candidates].find((list) => list.isError);
  return (
    <>
      <title>Dashboard | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">
        {greeting()}, {state.user.full_name}
      </h1>
      {failed?.error && <LoadFailed error={failed.error} onRetry={failed.refetch} />}
      {/* Everything below the agenda waits for it, so that it does not push the page down. */}
      {agenda.isFetched ? (
        <>
          <Today query={agenda} />
          <div
            className={`grid gap-4 compact:gap-3 ${job ? "xl:grid-cols-[minmax(0,1fr)_20rem]" : ""}`}
          >
            <div className="min-w-0 space-y-4 compact:space-y-3">
              <Totals
                candidates={candidates.data?.total}
                jobs={jobs.data?.items}
                more={(jobs.data?.total ?? 0) > (jobs.data?.items.length ?? 0)}
              />
              <GetStarted
                noCandidates={candidates.data?.total === 0}
                noOpenJob={jobs.isSuccess && !job}
                hasJobs={(jobs.data?.total ?? 0) > 0}
              />
              {jobs.isPending && <Loading what="jobs" rows={5} />}
              {job && <Scores job={job} open={open} onPick={setPicked} />}
            </div>
            {job && (
              <div className="grid min-w-0 gap-4 md:max-xl:grid-cols-2 xl:grid-rows-[auto_1fr] compact:gap-3">
                <Progress job={job} />
                <NextPeople job={job} />
              </div>
            )}
          </div>
        </>
      ) : (
        <Loading what="your day" rows={5} />
      )}
    </>
  );
}

interface TotalsProps {
  candidates?: number;
  jobs?: JobSummary[];
  /** There are more jobs than the newest ones, which are counted here. */
  more: boolean;
}

function Totals({ candidates, jobs, more }: TotalsProps) {
  const open = jobs?.filter((job) => job.status === "open");
  const sum = (list: "none" | "shortlist") =>
    open?.reduce((total, job) => total + job.decisions[list], 0);
  const note = more ? `In your newest ${jobs?.length} jobs` : undefined;
  return (
    <StatTiles>
      <StatTile icon={Users} value={candidates} label="Candidates" to="/candidates" />
      <StatTile
        icon={BriefcaseBusiness}
        value={open?.length}
        label="Open jobs"
        note={note}
        to="/jobs"
      />
      <StatTile icon={ListChecks} value={sum("none")} label="Waiting for your decision" note={note} />
      <StatTile icon={Star} value={sum("shortlist")} label="On a shortlist" note={note} />
    </StatTiles>
  );
}

interface GetStartedProps {
  noCandidates: boolean;
  noOpenJob: boolean;
  hasJobs: boolean;
}

function GetStarted({ noCandidates, noOpenJob, hasJobs }: GetStartedProps) {
  if (!noCandidates && !noOpenJob) return null;
  return (
    <div className="grid gap-4 md:grid-cols-2 compact:gap-3">
      {noCandidates && (
        <section className="sheet p-6">
          <h2 className="text-lg font-semibold">Add some resumes</h2>
          <p className="text-muted mt-2 mb-6">
            Cherryproof reads each one and builds a profile you can check and correct.
          </p>
          <ButtonLink to="/resumes">Upload resumes</ButtonLink>
        </section>
      )}
      {noOpenJob && (
        <section className="sheet p-6">
          <h2 className="text-lg font-semibold">{hasJobs ? "Open a job" : "Add a job"}</h2>
          <p className="text-muted mt-2 mb-6">
            {hasJobs
              ? "None of your jobs are open. Candidates are compared with open jobs only."
              : "Paste a job description, and Cherryproof lists the skills and experience it asks for."}
          </p>
          <ButtonLink to={hasJobs ? "/jobs" : "/jobs/new"}>
            {hasJobs ? "See your jobs" : "Add a job"}
          </ButtonLink>
        </section>
      )}
    </div>
  );
}

const EVERYONE = { decision: "", text: "", applicantsOnly: false } as const;
const TO_REVIEW = { ...EVERYONE, decision: "none" } as const;

interface ScoresProps {
  job: JobSummary;
  open: JobSummary[];
  onPick: (id: string) => void;
}

/** How well everyone fits one job. The choice of job also decides what the cards around it show. */
function Scores({ job, open, onPick }: ScoresProps) {
  const matching = useMatchingOverview(job.id);
  const { data } = matching;
  const half = data?.distribution
    .filter((band) => band.from_percent >= HALF)
    .reduce((sum, band) => sum + band.scores, 0);
  return (
    <section aria-labelledby="scores" className="sheet p-5 sm:p-6 compact:px-4.5 compact:py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="scores" className="text-lg font-semibold wrap-anywhere">
            <Link to={`/jobs/${job.id}/matches`} className="hover:text-link">
              {job.title}
            </Link>
          </h2>
          <p className="text-muted text-sm">How well your candidates fit this job</p>
        </div>
        <div className="flex min-w-0 items-center gap-2">
          {open.length > 1 && (
            <select
              aria-label="Job to show"
              value={job.id}
              onChange={(event) => onPick(event.target.value)}
              className="border-button-line hover:border-leaf bg-field picker h-11 max-w-52 min-w-0 rounded-full border pl-4 text-sm"
            >
              {open.map(({ id, title }) => (
                <option key={id} value={id}>
                  {title}
                </option>
              ))}
            </select>
          )}
          <RoundLink to={`/jobs/${job.id}/matches`} label={`See everyone for ${job.title}`} />
        </div>
      </div>
      {matching.isError && (
        <div className="mt-4">
          <LoadFailed error={matching.error} onRetry={matching.refetch} />
        </div>
      )}
      {data && data.scores === 0 && (
        <p className="text-muted mt-6">
          Scores appear here once your candidates are compared with this job.
        </p>
      )}
      {(matching.isPending || (data && data.scores > 0)) && (
        <>
          <dl className="mt-5 flex flex-wrap gap-x-12 gap-y-3">
            <Figure label="People compared" value={data?.scores}>
              {data && data.outdated > 0 && (
                <span className="bg-caution text-caution-ink rounded-full px-2.5 py-0.5 text-xs font-semibold">
                  {data.outdated} out of date
                </span>
              )}
            </Figure>
            <Figure label={`Score of ${HALF}% or more`} value={half} />
          </dl>
          {/* The space is kept while it loads, so that the rest of the page does not jump. */}
          <div className={`mt-4 min-h-65 ${matching.isPlaceholderData ? "opacity-60" : ""}`}>
            {data && (
              <Suspense fallback={<Loading what="chart" />}>
                <ScoreColumns data={data} />
              </Suspense>
            )}
          </div>
        </>
      )}
    </section>
  );
}

interface FigureProps {
  label: string;
  value?: number;
  children?: ReactNode;
}

function Figure({ label, value, children }: FigureProps) {
  return (
    <div>
      <dt className="text-muted text-sm">{label}</dt>
      <dd className="mt-0.5 flex min-h-10 items-center gap-2.5 text-3xl font-medium tracking-tight">
        {value?.toLocaleString("en")}
        {children && <span className="flex tracking-normal">{children}</span>}
      </dd>
    </div>
  );
}

/** How far the review of one job is, and the way to go on with it. */
function Progress({ job }: { job: JobSummary }) {
  const matches = useMatches(job.id, 0, EVERYONE);
  const { data } = matches;
  const address = `/jobs/${job.id}/matches`;
  return (
    <section aria-labelledby="progress" className="sheet flex min-h-60 flex-col p-5 md:max-xl:only:col-span-2 sm:p-6 compact:px-4.5 compact:py-4">
      <h2 id="progress" className="text-lg font-semibold">
        Review progress
      </h2>
      {matches.isPending && (
        <p role="status" className="text-muted mt-1">
          Loading people
        </p>
      )}
      {matches.isError && <p className="text-danger mt-1">{matches.error.message}</p>}
      {data && <ProgressOf list={data} address={address} />}
    </section>
  );
}

function ProgressOf({ list, address }: { list: MatchList; address: string }) {
  const { none, shortlist, maybe, no } = list.decisions;
  const total = none + shortlist + maybe + no;
  if (total === 0) {
    return (
      <>
        <p className="text-muted mt-1 mb-6">Nobody has been compared with this job yet.</p>
        <ButtonLink to={address} className="mt-auto w-full">
          Match candidates
        </ButtonLink>
      </>
    );
  }
  const done = total - none;
  return (
    <>
      <p className="text-sm">{done === 0 ? "Not started" : none === 0 ? "Finished" : "In progress"}</p>
      <div aria-hidden className="bg-raised mt-4 h-7 overflow-hidden rounded-lg forced-colors:border">
        <div
          className="hatched bg-leaf h-full rounded-lg transition-[width] duration-500 ease-out motion-reduce:transition-none forced-colors:bg-[Highlight]"
          style={{ width: percent(done / total) }}
        />
      </div>
      <p className="mt-4 text-lg font-semibold">
        {done} of {total} reviewed
      </p>
      <p className="text-muted mb-5 text-sm">
        {done === 0
          ? "You have not decided about anyone yet."
          : `${shortlist} on the shortlist, ${maybe} maybe, ${no} no`}
      </p>
      <ButtonLink
        to={none > 0 ? `${address}?list=none` : address}
        variant="outline"
        className="mt-auto w-full"
      >
        {none > 0 ? `Review ${none} ${none === 1 ? "person" : "people"}` : "Open the ranking"}
      </ButtonLink>
    </>
  );
}

const SHOWN_PEOPLE = 3;

/** The best scores among the people nobody has decided about. */
function NextPeople({ job }: { job: JobSummary }) {
  const people = useMatches(job.id, 0, TO_REVIEW).data?.items.slice(0, SHOWN_PEOPLE) ?? [];
  if (people.length === 0) return null;
  return (
    <section aria-labelledby="next" className="sheet p-5 pb-2.5 sm:p-6 sm:pb-3.5 compact:px-4.5 compact:pt-4 compact:pb-2">
      <h2 id="next" className="mb-1 text-lg font-semibold">
        Next to review
      </h2>
      <ul className="-mx-3">
        {people.map((person) => (
          <PersonRow key={person.id} person={person} jobId={job.id} />
        ))}
      </ul>
    </section>
  );
}

function PersonRow({ person, jobId }: { person: MatchSummary; jobId: string }) {
  return (
    <li className="hover:bg-panel relative grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-4 rounded-2xl px-3 py-2.5 transition-colors">
      <Avatar name={person.candidate_name} />
      <div className="min-w-0">
        <Link
          to={`/jobs/${jobId}/matches?list=none&person=${person.id}`}
          className="font-medium wrap-anywhere after:absolute after:inset-0 after:rounded-2xl"
        >
          {nameOf(person)}
        </Link>
        <p className="text-muted text-sm wrap-anywhere">
          {person.latest_title ?? "No job title found"}
        </p>
      </div>
      <p className="text-right font-semibold tabular-nums">{percent(person.score)}</p>
    </li>
  );
}
