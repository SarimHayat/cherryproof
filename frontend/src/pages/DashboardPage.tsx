import { BriefcaseBusiness, ChevronRight, ListChecks, Star, Users } from "lucide-react";
import { lazy, type ReactNode, Suspense, useState } from "react";
import { Link } from "react-router";
import { Avatar } from "@/components/Avatar";
import { ButtonLink } from "@/components/ButtonLink";
import { Gauge } from "@/components/Gauge";
import { LoadFailed, Loading } from "@/components/Loading";
import { RoundLink } from "@/components/RoundLink";
import { StatTile, StatTiles } from "@/components/StatTile";
import { HALF, useMatchingOverview, useOverview } from "@/features/analytics/api";
import { useSession } from "@/features/auth/session";
import { useCandidates } from "@/features/candidates/api";
import { useAgenda } from "@/features/hiring/api";
import { Today } from "@/features/hiring/Today";
import { type JobSummary, useJobs } from "@/features/jobs/api";
import { type MatchList, type MatchSummary, useMatches } from "@/features/matching/api";
import { DECISIONS, nameOf, percent } from "@/features/matching/format";

const charts = () => import("@/features/analytics/DashboardCharts");
const ScoreColumns = lazy(() => charts().then((all) => ({ default: all.ScoreColumns })));
const Applications = lazy(() => charts().then((all) => ({ default: all.Applications })));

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
              {job && <NextPeople job={job} />}
            </div>
            {job && (
              <div className="grid min-w-0 gap-4 md:max-xl:grid-cols-2 xl:grid-rows-[auto_1fr] compact:gap-3">
                <Progress job={job} />
                <BestFit job={job} />
              </div>
            )}
          </div>
          <RecentApplications />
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
            <Link to={`/jobs/${job.id}/matches`} className="hover:text-action">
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
              className="border-button-line hover:border-action bg-field picker h-11 max-w-52 min-w-0 rounded-full border pl-4 text-sm"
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
    <section aria-labelledby="progress" className="sheet flex min-h-60 flex-col p-5 sm:p-6 compact:px-4.5 compact:py-4">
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
          className="hatched bg-action h-full rounded-lg transition-[width] duration-500 ease-out motion-reduce:transition-none forced-colors:bg-[Highlight]"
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

/** The person with the highest score. A score only says how much a resume and a job overlap. */
function BestFit({ job }: { job: JobSummary }) {
  const best = useMatches(job.id, 0, EVERYONE).data?.items[0];
  if (!best) return null;
  return (
    <section aria-labelledby="best" className="sheet flex flex-col p-5 sm:p-6 compact:px-4.5 compact:py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="best" className="text-lg font-semibold">
            Highest score
          </h2>
          <p className="text-muted text-sm wrap-anywhere">For {job.title}</p>
        </div>
        <RoundLink to={`/matches/${best.id}`} label={`Explain the score of ${nameOf(best)}`} />
      </div>
      <div className="my-auto pt-5">
        <Gauge share={best.score}>
          <p className="text-3xl font-medium tracking-tight">{percent(best.score)}</p>
          <p className="text-muted text-sm">fit</p>
        </Gauge>
        <p className="mt-5 text-center">
          <Link
            to={`/candidates/${best.candidate_id}`}
            className="hover:text-action font-semibold wrap-anywhere"
          >
            {nameOf(best)}
          </Link>
          <span className="text-muted block text-sm wrap-anywhere">
            {best.latest_title ?? "No job title found"}
          </span>
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-3 pt-5 text-center">
        <div>
          <dt className="text-muted text-sm">Required skills</dt>
          <dd className="mt-0.5 font-semibold tabular-nums">
            {best.required_skills > 0
              ? `${best.required_skills_found} of ${best.required_skills}`
              : "None asked for"}
          </dd>
        </div>
        <div>
          <dt className="text-muted text-sm">Your decision</dt>
          <dd className="mt-0.5 font-semibold">
            {best.decision ? DECISIONS[best.decision] : "Not yet"}
          </dd>
        </div>
      </dl>
    </section>
  );
}

const SHOWN_PEOPLE = 3;

/** The best scores among the people nobody has decided about. */
function NextPeople({ job }: { job: JobSummary }) {
  const people = useMatches(job.id, 0, TO_REVIEW).data?.items.slice(0, SHOWN_PEOPLE) ?? [];
  if (people.length === 0) return null;
  return (
    <section aria-labelledby="next" className="px-1 pt-2">
      <h2 id="next" className="mb-1 px-3 text-lg font-semibold">
        Next to review
      </h2>
      <ul>
        {people.map((person) => (
          <PersonRow key={person.id} person={person} jobId={job.id} />
        ))}
      </ul>
    </section>
  );
}

function PersonRow({ person, jobId }: { person: MatchSummary; jobId: string }) {
  return (
    <li className="hover:bg-panel relative grid grid-cols-[auto_minmax(0,1fr)_auto_auto] items-center gap-x-4 rounded-2xl px-3 py-2.5 transition-colors sm:grid-cols-[auto_minmax(0,1fr)_minmax(0,1fr)_8.5rem_3.5rem_auto]">
      <Avatar name={person.candidate_name} />
      <div className="min-w-0 sm:contents">
        <Link
          to={`/jobs/${jobId}/matches?list=none&person=${person.id}`}
          className="font-medium wrap-anywhere after:absolute after:inset-0 after:rounded-2xl"
        >
          {nameOf(person)}
        </Link>
        <p className="text-muted wrap-anywhere max-sm:text-sm">
          {person.latest_title ?? "No job title found"}
        </p>
      </div>
      <p className="text-muted text-sm max-sm:hidden">
        {person.required_skills > 0 &&
          `${person.required_skills_found} of ${person.required_skills} skills`}
      </p>
      <p className="text-right font-semibold tabular-nums">{percent(person.score)}</p>
      <ChevronRight aria-hidden className="text-muted size-4.5" />
    </li>
  );
}

/** Shown only when there is something to count. The cards above say how to get started. */
function RecentApplications() {
  const overview = useOverview();
  if (!overview.data?.applications) return null;
  return (
    <section aria-labelledby="applications" className="space-y-4 pt-4 compact:space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="applications" className="text-lg font-semibold tracking-tight">
          Applications
        </h2>
        <RoundLink to="/analytics" label="See all analytics" />
      </div>
      <Suspense fallback={<Loading what="charts" />}>
        <Applications data={overview.data} />
      </Suspense>
    </section>
  );
}
