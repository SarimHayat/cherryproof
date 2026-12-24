import { Link } from "react-router";
import { formatDay } from "@/features/candidates/format";
import { percent } from "@/features/matching/format";
import { HALF, type MatchingOverview, type Overview } from "./api";
import { ChartCard } from "./ChartCard";

const count = (value: number, one: string, many = `${one}s`) =>
  `${value.toLocaleString("en")} ${value === 1 ? one : many}`;

const SHORT_DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const MONTH = new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric" });

function periodLabel(start: string, period: Overview["period"]): string {
  const day = new Date(`${start}T00:00`);
  if (period === "week") return SHORT_DAY.format(day);
  return period === "month" ? MONTH.format(day) : String(day.getFullYear());
}

export function ApplicationTrend({ data }: { data: Overview }) {
  const total = data.applications;
  const first = data.trend[0];
  return (
    <ChartCard
      title="Applications over time"
      note={
        first &&
        `${count(total, "application")} since ${formatDay(first.start)}, counted per ${data.period}.${
          data.period === "week" ? " Weeks start on Monday." : ""
        }`
      }
      shape="columns"
      headings={[data.period === "week" ? "Week of" : "Period", "Applications"]}
      points={data.trend.map(({ start, applications }) => ({
        label: periodLabel(start, data.period),
        value: applications,
        text: count(applications, "application"),
      }))}
      empty={
        <p>
          No applications recorded yet. Select{" "}
          <Link to="/candidates" className="text-ink underline">
            candidates
          </Link>{" "}
          and add them to a job.
        </p>
      }
    />
  );
}

export function ApplicantsPerJob({ data }: { data: Overview }) {
  return (
    <ChartCard
      title="Applicants per job"
      note={
        data.jobs_not_shown > 0
          ? `The ${data.applicants_per_job.length} jobs with the most applicants. ${count(data.jobs_not_shown, "more job")} not shown.`
          : undefined
      }
      shape="rows"
      headings={["Job", "Applicants"]}
      points={data.applicants_per_job.map((job) => ({
        label: job.status === "open" ? job.title : `${job.title} (${job.status})`,
        value: job.applicants,
        text: count(job.applicants, "applicant"),
        to: `/candidates?job=${job.job_id}`,
      }))}
      empty={data.applicants_per_job.length > 0 ? "None of your jobs have applicants yet." : "No jobs yet."}
    />
  );
}

export function CommonSkills({ data }: { data: Overview }) {
  return (
    <ChartCard
      title="Most common skills"
      note="How many candidates have each skill in their profile."
      shape="rows"
      headings={["Skill", "Candidates"]}
      points={data.skills.map((skill) => ({
        label: skill.name,
        value: skill.candidates,
        text: count(skill.candidates, "candidate"),
        to: `/candidates?skill=${encodeURIComponent(skill.name)}`,
      }))}
      empty="No skills found in your candidates' profiles yet."
    />
  );
}

export function ExperienceSpread({ data }: { data: Overview }) {
  const unknown = data.unknown_experience;
  return (
    <ChartCard
      title="Years of experience"
      note={
        unknown > 0
          ? `${count(unknown, "candidate")} not counted, because no usable job dates were found.`
          : "Time worked in all jobs together. Jobs at the same time count once."
      }
      shape="columns"
      headings={["Experience", "Candidates"]}
      points={data.experience.map((band) => ({
        label:
          band.to_years === null
            ? `${band.from_years} or more`
            : band.from_years === 0
              ? `Under ${band.to_years}`
              : `${band.from_years} to ${band.to_years}`,
        value: band.candidates,
        text: count(band.candidates, "candidate"),
        to: `/candidates?experience=${band.from_years}-${band.to_years ?? ""}`,
      }))}
      empty={
        unknown > 0
          ? "No usable job dates were found in any profile."
          : "No candidates yet."
      }
    />
  );
}

export const scorePoints = (data: MatchingOverview) =>
  data.distribution.map((band) => ({
    label: `${band.from_percent}–${band.to_percent}%`,
    value: band.scores,
    text: count(band.scores, "score"),
    bright: band.from_percent >= HALF,
  }));

export function ScoreSpread({ data }: { data: MatchingOverview }) {
  return (
    <ChartCard
      title="Matching scores"
      note={`${count(data.scores, "score")}, the newest for each candidate and job. A low score means little overlap with the job, not a bad candidate.`}
      shape="columns"
      headings={["Score", "How many"]}
      points={scorePoints(data)}
      empty="No scores yet. Open a job and match candidates."
    />
  );
}

export function SkillCoverage({ data }: { data: MatchingOverview }) {
  const hidden = data.requirements - data.coverage.length;
  return (
    <ChartCard
      title="Required skills your candidates have"
      note={`The share of scored candidates whose resume shows each required skill, hardest to find first.${
        hidden > 0 ? ` ${count(hidden, "more skill")} with better coverage not shown.` : ""
      }`}
      shape="rows"
      full={1}
      headings={["Required skill", "Candidates who show it"]}
      points={data.coverage.map((skill) => ({
        label: skill.requirement,
        value: skill.found / skill.candidates,
        text: `${skill.found} of ${skill.candidates} (${percent(skill.found / skill.candidates)})`,
      }))}
      empty={
        data.scores > 0
          ? "These jobs do not ask for any required skills."
          : "This needs scores. Open a job and match candidates."
      }
    />
  );
}
