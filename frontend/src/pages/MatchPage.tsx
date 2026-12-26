import { type ReactNode, useState } from "react";
import { Link, useParams } from "react-router";
import { ApiError } from "@/api/client";
import { Avatar } from "@/components/Avatar";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Gauge } from "@/components/Gauge";
import { LoadFailed, Loading } from "@/components/Loading";
import { Section } from "@/components/Section";
import { formatDay, formatMonths } from "@/features/candidates/format";
import {
  COMPONENT_NAMES,
  COMPONENTS,
  type ComponentName,
  type MatchDetail,
  useMatch,
} from "@/features/matching/api";
import {
  CONFIDENCE,
  formatYears,
  nameOf,
  partOf,
  percent,
  REASONS,
} from "@/features/matching/format";
import { DecisionButtons } from "@/features/matching/Decision";
import { Meter } from "@/features/matching/Meter";

export function MatchPage() {
  const { id = "" } = useParams();
  const match = useMatch(id);
  if (match.isPending) return <Loading what="the match" />;
  if (match.isError) {
    if (match.error instanceof ApiError && [404, 422].includes(match.error.status)) {
      return (
        <div className="space-y-4 compact:space-y-3">
          <title>Match not found | Cherryproof</title>
          <h1 className="text-2xl font-semibold tracking-tight">Match not found</h1>
          <p className="text-muted">The job or the candidate may have been deleted.</p>
          <ButtonLink to="/jobs" variant="outline">
            See all jobs
          </ButtonLink>
        </div>
      );
    }
    return <LoadFailed error={match.error} onRetry={match.refetch} />;
  }
  return <MatchView match={match.data} />;
}

function MatchView({ match }: { match: MatchDetail }) {
  const name = nameOf(match);
  return (
    <>
      <title>{`${name} for ${match.job_title} | Cherryproof`}</title>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-center gap-4">
          <Avatar name={match.candidate_name} size="large" tone={match.decision} />
          <div className="min-w-0">
            <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{name}</h1>
            <p className="text-muted mt-1 wrap-anywhere">Compared with {match.job_title}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <ButtonLink to={`/jobs/${match.job_id}/matches`} variant="outline">
            Open the ranking
          </ButtonLink>
          <ButtonLink to={`/candidates/${match.candidate_id}`} variant="outline">
            See profile
          </ButtonLink>
        </div>
      </div>
      {!match.is_newest && (
        <p className="notice p-4">
          This is an earlier score, from {formatDay(match.created_at)}. The newest one is on the
          candidate&apos;s profile.
        </p>
      )}
      {match.is_newest && match.is_outdated && (
        <p className="notice p-4">
          Something has changed since this score was calculated. Update the scores in the{" "}
          <Link to={`/jobs/${match.job_id}/matches`} className="underline">
            ranking
          </Link>
          .
        </p>
      )}
      <div className="max-w-sm">
        <DecisionButtons
          jobId={match.job_id}
          candidateId={match.candidate_id}
          name={name}
          decision={match.decision}
        />
      </div>
      <Total match={match} />
      <div className="grid items-start gap-4 lg:grid-cols-2 compact:gap-3">
        <div className="min-w-0 space-y-4 compact:space-y-3">
          <Skills match={match} />
          {counts(match, "tfidf") && <SharedWords match={match} />}
        </div>
        <div className="min-w-0 space-y-4 compact:space-y-3">
          <Meaning match={match} />
          <Experience match={match} />
        </div>
      </div>
    </>
  );
}

/** Shared words only serve to compare methods. They are left out while they count for nothing. */
function counts(match: MatchDetail, name: ComponentName): boolean {
  return name !== "tfidf" || partOf(match, name).weight > 0;
}

function Total({ match }: { match: MatchDetail }) {
  return (
    <section className="sheet grid gap-x-12 gap-y-8 p-5 sm:p-7 lg:grid-cols-[17rem_1fr] compact:px-4.5 compact:py-4">
      <div>
        <h2 className="text-lg font-semibold">Relevance to this job</h2>
        <div className="my-5">
          <Gauge key={match.id} share={match.score} fills>
            <p className="text-4xl font-medium tracking-tight">{percent(match.score)}</p>
          </Gauge>
        </div>
        <p className="mt-4 font-medium">{CONFIDENCE[match.confidence]}</p>
        <ul className="text-muted mt-1 space-y-1 text-sm">
          {match.confidence_reasons.map((reason) => (
            <li key={reason}>{REASONS[reason]}</li>
          ))}
        </ul>
      </div>
      <div className="min-w-0">
        <table className="w-full">
          <caption className="mb-3 text-left text-lg font-semibold">How the score is made up</caption>
          <thead className="text-muted text-left text-sm">
            <tr>
              <th scope="col" className="pb-2 font-normal">
                Part
              </th>
              <th scope="col" className="w-16 pb-2 text-right font-normal">
                Score
              </th>
              <th scope="col" className="w-16 pb-2 text-right font-normal">
                Weight
              </th>
              <th scope="col" className="w-16 pb-2 text-right font-normal">
                Points
              </th>
            </tr>
          </thead>
          <tbody>
            {COMPONENT_NAMES.filter((name) => counts(match, name)).map((name) => (
              <PartRow key={name} match={match} name={name} />
            ))}
          </tbody>
        </table>
        <p className="text-muted mt-4 text-sm">
          Points are the score times the weight, and add up to the total before rounding. The
          weights are a starting point, not a validated way to choose people. You can change them
          under{" "}
          <Link to="/settings/scoring" className="text-ink underline">
            Scoring weights
          </Link>
          .
        </p>
      </div>
    </section>
  );
}

function PartRow({ match, name }: { match: MatchDetail; name: ComponentName }) {
  const { score, weight } = partOf(match, name);
  return (
    <tr className="border-line border-t align-top tabular-nums">
      <th scope="row" className="py-3 pr-4 text-left font-medium">
        {COMPONENTS[name].label}
        <div className="mt-2">{score !== null && <Meter share={score} />}</div>
      </th>
      <td className="py-3 text-right">{score === null ? "None" : percent(score)}</td>
      <td className="py-3 text-right">{percent(weight)}</td>
      <td className="py-3 text-right font-semibold">{((score ?? 0) * weight * 100).toFixed(1)}</td>
    </tr>
  );
}

interface PartProps {
  name: ComponentName;
  empty: string | false;
  children: ReactNode;
}

function Part({ name, empty, children }: PartProps) {
  return (
    <div className="sheet min-w-0 p-5 sm:p-7 compact:px-4.5 compact:py-4">
      <Section title={COMPONENTS[name].label}>
        <p className="text-muted mb-5">{COMPONENTS[name].about}</p>
        {empty ? <p>{empty}</p> : children}
      </Section>
    </div>
  );
}

function Quote({ children }: { children: ReactNode }) {
  return (
    <blockquote className="bg-panel mt-1.5 rounded-lg px-3 py-2 text-sm wrap-anywhere">
      {children}
    </blockquote>
  );
}

function Skills({ match }: { match: MatchDetail }) {
  const { checks } = match.skills;
  const groups = [
    { importance: "required", title: "Required" },
    { importance: "preferred", title: "Preferred" },
  ];
  return (
    <Part name="skills" empty={checks.length === 0 && "This job does not list any skills."}>
      <div className="space-y-6 compact:space-y-3">
        {groups.map(({ importance, title }) => {
          const items = checks.filter((check) => check.importance === importance);
          if (items.length === 0) return null;
          const found = items.filter((check) => check.found).length;
          return (
            <div key={importance}>
              <h3 className="mb-3 font-semibold">
                {title}: {found} of {items.length} found
              </h3>
              <ul className="space-y-3">
                {items.map((check, index) => (
                  <li key={index}>
                    <div className="flex flex-wrap justify-between gap-x-4">
                      <span className="font-medium wrap-anywhere">{check.requirement}</span>
                      <span className={check.found ? "text-found" : "text-muted"}>
                        {!check.found && "Not found in the resume"}
                        {check.found &&
                          (check.found === check.requirement ? "Found" : `Found ${check.found}`)}
                      </span>
                    </div>
                    {check.evidence && check.evidence !== check.found && (
                      <Quote>{check.evidence}</Quote>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </Part>
  );
}

type Role = MatchDetail["experience"]["checks"][number]["roles"][number];

function reasonFor({ reason, match }: Role): string {
  switch (reason) {
    case "skill":
      return `Counts in full. It shows ${match}.`;
    case "skill_title":
      return `Counts in full. The job title is close to ${match}.`;
    case "job_title":
      return `Counts in full. The job title is close to ${match}.`;
    case "related_job_title":
      return `Counts for half. The job title is related to ${match}, but does not prove the experience.`;
    case "unrelated":
      return "Does not count. No link to this requirement was found.";
  }
}

function Experience({ match }: { match: MatchDetail }) {
  const { checks, years_score: years, skills_score: skills } = match.experience;
  return (
    <Part name="experience" empty={checks.length === 0 && "This job does not ask for a number of years."}>
      <ul className="space-y-8">
        {checks.map((check, index) => (
          <li key={index}>
            <h3 className="font-semibold wrap-anywhere">{check.requirement}</h3>
            <p className="mt-1">
              {formatYears(check.relevant_years)} relevant, {formatYears(check.needed_years)} asked
              for
            </p>
            <ul className="mt-4 space-y-3">
              {check.roles.map((role, position) => (
                <li key={position}>
                  <div className="flex justify-between gap-4">
                    <span className="min-w-0 font-medium wrap-anywhere">
                      {[role.title, role.company].filter(Boolean).join(", ")}
                    </span>
                    <span className={`shrink-0 ${role.counts ? "text-found" : "text-muted"}`}>
                      {role.months ? formatMonths(role.months) : "No usable dates"}
                    </span>
                  </div>
                  <p className="text-muted text-sm wrap-anywhere">{reasonFor(role)}</p>
                </li>
              ))}
              {check.roles.length === 0 && (
                <li className="text-muted">No jobs were found in this resume.</li>
              )}
            </ul>
          </li>
        ))}
      </ul>
      {years != null && skills != null && (
        <p className="mt-5">
          The years cover {percent(years)} of what is asked. The skills score is {percent(skills)},
          so they count for {percent(years * skills)}.
        </p>
      )}
      <p className="text-muted mt-5 text-sm">Months in two jobs at once are counted once.</p>
    </Part>
  );
}

const FIRST_PAIRS = 4;

function Meaning({ match }: { match: MatchDetail }) {
  const { pairs } = match.semantic;
  const [all, setAll] = useState(false);
  // One line more is shorter than a button that hides it.
  const long = pairs.length > FIRST_PAIRS + 1;
  return (
    <Part name="semantic" empty={pairs.length === 0 && "This job has no requirements."}>
      <p className="text-muted mb-5 text-sm">
        Even very similar sentences rarely reach 80%, and unrelated ones often get 10 to 30%.
      </p>
      <ul className="space-y-4 compact:space-y-3">
        {(long && !all ? pairs.slice(0, FIRST_PAIRS) : pairs).map((pair, index) => (
          <li key={index}>
            <div className="flex justify-between gap-4">
              <span className="font-medium wrap-anywhere">{pair.requirement}</span>
              <span className="tabular-nums">{percent(pair.similarity)}</span>
            </div>
            <Quote>{pair.resume ?? "Nothing to compare in this resume"}</Quote>
          </li>
        ))}
      </ul>
      {long && (
        <Button
          variant="outline"
          className="mt-5"
          aria-expanded={all}
          onClick={() => setAll(!all)}
        >
          {all ? "Show fewer" : `Show all ${pairs.length}`}
        </Button>
      )}
    </Part>
  );
}

function SharedWords({ match }: { match: MatchDetail }) {
  const { terms } = match.tfidf;
  return (
    <Part name="tfidf" empty={terms.length === 0 && "No distinctive words in common."}>
      <ul className="flex flex-wrap gap-2">
        {terms.map(({ term }) => (
          <li key={term} className="bg-panel rounded-lg px-3 py-1">
            {term}
          </li>
        ))}
      </ul>
    </Part>
  );
}
