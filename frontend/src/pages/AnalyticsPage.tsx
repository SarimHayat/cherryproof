import { useState } from "react";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { SelectField } from "@/components/SelectField";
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
      <title>Analytics | Symbolon</title>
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
      <section className="border-line max-w-xl rounded-lg border border-dashed p-6">
        <h2 className="text-lg font-semibold">Nothing to count yet</h2>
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
      <dl className="border-line grid gap-x-10 gap-y-5 border-y py-5 sm:grid-cols-3">
        <Figure label="Candidates" value={data.candidates} />
        <Figure
          label="Jobs"
          value={jobs}
          note={`${data.jobs.open} open, ${data.jobs.draft} draft, ${data.jobs.closed} closed`}
        />
        <Figure label="Applications" value={data.applications} />
      </dl>
      <section aria-labelledby="people" className="space-y-5 pt-4">
        <h2 id="people" className="text-lg font-semibold">
          Candidates and applications
        </h2>
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <ApplicationTrend data={data} />
          <ExperienceSpread data={data} />
          <CommonSkills data={data} />
          <ApplicantsPerJob data={data} />
        </div>
      </section>
      <Matching />
    </>
  );
}

function Figure({ label, value, note }: { label: string; value: number; note?: string }) {
  return (
    <div>
      <dt className="text-muted">{label}</dt>
      <dd>
        <p className="text-2xl font-semibold tracking-tight">{value.toLocaleString("en")}</p>
        {note && <p className="text-muted mt-1 text-sm">{note}</p>}
      </dd>
    </div>
  );
}

function Matching() {
  const [jobId, setJobId] = useState("");
  const matching = useMatchingOverview(jobId);
  const { data } = matching;
  return (
    <section aria-labelledby="matching" className="space-y-5 pt-4">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h2 id="matching" className="text-lg font-semibold">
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
        <p className="border-warning/40 bg-warning/5 text-warning rounded-lg border p-3">
          {data.outdated} of {data.scores} scores {data.outdated === 1 ? "is" : "are"} out of date.
          Update them on the matches page of the job.
        </p>
      )}
      {data && (
        <div
          className={`grid items-start gap-6 lg:grid-cols-2 ${matching.isPlaceholderData ? "opacity-60" : ""}`}
        >
          <SkillCoverage data={data} />
          <ScoreSpread data={data} />
        </div>
      )}
    </section>
  );
}
