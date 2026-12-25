import { BriefcaseBusiness, Inbox, Sparkles, Users } from "lucide-react";
import { useState } from "react";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { SelectField } from "@/components/SelectField";
import { StatTile, StatTiles } from "@/components/StatTile";
import { type Overview, useMatchingOverview, useOverview } from "@/features/analytics/api";
import {
  ApplicantsPerJob,
  ApplicationTrend,
  CommonSkills,
  ExperienceSpread,
  ScoreSpread,
  SkillCoverage,
} from "@/features/analytics/charts";
import { JobOptions } from "@/features/jobs/JobOptions";

export function AnalyticsPage() {
  const overview = useOverview();
  return (
    <>
      <title>Analytics | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
      {overview.isPending && <Loading what="your numbers" />}
      {overview.isError && <LoadFailed error={overview.error} onRetry={overview.refetch} />}
      {overview.data && <Report data={overview.data} />}
    </>
  );
}

function Report({ data }: { data: Overview }) {
  const jobs = data.jobs.open + data.jobs.draft + data.jobs.closed;
  if (data.candidates + jobs === 0) {
    return (
      <section className="sheet max-w-xl p-6">
        <h2 className="text-lg font-semibold tracking-tight">Nothing to count yet</h2>
        <p className="text-muted mt-2 mb-6">
          Charts appear here once you have added a job or uploaded resumes.
        </p>
        <div className="flex flex-wrap gap-3">
          <ButtonLink to="/jobs/new">Add a job</ButtonLink>
          <ButtonLink to="/resumes" variant="outline">
            Upload resumes
          </ButtonLink>
        </div>
      </section>
    );
  }
  return (
    <>
      <StatTiles>
        <StatTile icon={Users} value={data.candidates} label="Candidates" to="/candidates" />
        <StatTile
          icon={BriefcaseBusiness}
          value={jobs}
          label="Jobs"
          note={`${data.jobs.open} open, ${data.jobs.draft} draft, ${data.jobs.closed} closed`}
          to="/jobs"
        />
        <StatTile icon={Inbox} value={data.applications} label="Applications" />
        <StatTile
          icon={Sparkles}
          value={data.skills[0]?.name ?? "None yet"}
          label="Most common skill"
        />
      </StatTiles>
      <section aria-labelledby="people" className="space-y-4 pt-3 compact:space-y-3">
        <h2 id="people" className="text-lg font-semibold tracking-tight">
          Candidates and applications
        </h2>
        <div className="grid gap-4 lg:grid-cols-5 *:min-w-0 compact:gap-3">
          <div className="lg:col-span-3">
            <ApplicationTrend data={data} />
          </div>
          <div className="lg:col-span-2">
            <ExperienceSpread data={data} />
          </div>
          <div className="lg:col-span-2">
            <ApplicantsPerJob data={data} />
          </div>
          <div className="lg:col-span-3">
            <CommonSkills data={data} />
          </div>
        </div>
      </section>
      <Matching />
    </>
  );
}

function Matching() {
  const [jobId, setJobId] = useState("");
  const matching = useMatchingOverview(jobId);
  const { data } = matching;
  return (
    <section aria-labelledby="matching" className="space-y-4 pt-3 compact:space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h2 id="matching" className="text-lg font-semibold tracking-tight">
          Matching
        </h2>
        <div className="w-full sm:w-72">
          <SelectField
            label="Job"
            value={jobId}
            onChange={(event) => setJobId(event.target.value)}
          >
            <option value="">All jobs</option>
            <JobOptions selected={jobId} />
          </SelectField>
        </div>
      </div>
      {matching.isPending && <Loading what="scores" />}
      {matching.isError && <LoadFailed error={matching.error} onRetry={matching.refetch} />}
      {data && data.outdated > 0 && (
        <p className="notice p-4">
          {data.outdated} of {data.scores} scores {data.outdated === 1 ? "is" : "are"} out of date.
          Update them in the ranking of the job.
        </p>
      )}
      {data && (
        <div
          className={`grid gap-4 lg:grid-cols-2 compact:gap-3 ${matching.isPlaceholderData ? "opacity-60" : ""}`}
        >
          <SkillCoverage data={data} />
          <ScoreSpread data={data} />
        </div>
      )}
    </section>
  );
}
