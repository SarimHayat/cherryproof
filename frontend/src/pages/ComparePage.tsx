import { type CSSProperties, type ReactNode, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { ApiError } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Avatar } from "@/components/Avatar";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Checkbox } from "@/components/Checkbox";
import { LoadFailed, Loading } from "@/components/Loading";
import { SelectField } from "@/components/SelectField";
import { formatExperience } from "@/features/candidates/format";
import { compareAddress } from "@/features/candidates/SelectionBar";
import { JobOptions } from "@/features/jobs/JobOptions";
import {
  COMPONENT_NAMES,
  COMPONENTS,
  type Comparison,
  type MatchDetail,
  useComparison,
  useRunMatching,
} from "@/features/matching/api";
import { CONFIDENCE, formatYears, partOf, percent } from "@/features/matching/format";
import { Meter } from "@/features/matching/Meter";

/** Puts two to four candidates side by side, measured on what one job asks for. */
export function ComparePage() {
  const [address, setAddress] = useSearchParams();
  const jobId = address.get("job") ?? "";
  const ids = [...new Set(address.getAll("candidate"))];
  const comparison = useComparison(jobId, ids);
  return (
    <>
      <title>Compare candidates | Cherryproof</title>
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Compare candidates</h1>
        <p className="text-muted mt-1 max-w-2xl">
          Everyone is measured on what one job asks for, in the same way. The scores are not hiring
          recommendations.
        </p>
      </div>
      {ids.length < 2 ? (
        <div className="space-y-4">
          <p>Select two to four candidates first.</p>
          <ButtonLink to="/candidates">See candidates</ButtonLink>
        </div>
      ) : (
        <>
          <div className="max-w-md">
            <SelectField
              label="Job"
              value={jobId}
              onChange={(event) => {
                address.set("job", event.target.value);
                setAddress(address);
              }}
            >
              <option value="" disabled>
                Choose a job to compare them on
              </option>
              <JobOptions selected={jobId} />
            </SelectField>
          </div>
          {jobId && comparison.isPending && <Loading what="the comparison" />}
          {comparison.isError && (
            <ComparisonFailed error={comparison.error} onRetry={comparison.refetch} />
          )}
          {comparison.data && <Result comparison={comparison.data} />}
        </>
      )}
    </>
  );
}

function ComparisonFailed({ error, onRetry }: { error: Error; onRetry: () => void }) {
  if (error instanceof ApiError && [404, 422].includes(error.status)) {
    return (
      <div className="space-y-4">
        <Alert>
          {error.status === 404
            ? `${error.message} It may have been deleted.`
            : "This address does not name two to four candidates and a job."}
        </Alert>
        <ButtonLink to="/candidates" variant="outline">
          Choose candidates again
        </ButtonLink>
      </div>
    );
  }
  return <LoadFailed error={error} onRetry={onRetry} />;
}

type Person = Comparison["candidates"][number];
type Compared = Person & { match: MatchDetail };

const nameOf = (person: Person) => person.full_name ?? "Name not found";

function Result({ comparison }: { comparison: Comparison }) {
  const ready = comparison.candidates.filter((person): person is Compared => person.match !== null);
  return ready.length < comparison.candidates.length ? (
    <NotScored comparison={comparison} />
  ) : (
    <Table comparison={comparison} people={ready} />
  );
}

function NotScored({ comparison }: { comparison: Comparison }) {
  const run = useRunMatching(comparison.job_id);
  const missing = comparison.candidates.filter((person) => !person.match).map(nameOf);
  const isOpen = comparison.job_status === "open";
  return (
    <section className="sheet max-w-2xl space-y-4 p-6">
      <p className="wrap-anywhere">
        No up-to-date score for this job: {missing.join(", ")}.{" "}
        {isOpen
          ? "Update the scores, so that everyone is measured in the same way."
          : comparison.job_status === "draft"
            ? "Check the requirements and open the job first."
            : "This job is closed. Reopen it to update the scores."}
      </p>
      {isOpen ? (
        <Button busy={run.isPending} onClick={() => run.mutate()}>
          Update scores
        </Button>
      ) : (
        <ButtonLink to={`/jobs/${comparison.job_id}`}>See job</ButtonLink>
      )}
      {run.isError && <Alert>{run.error.message}</Alert>}
    </section>
  );
}

interface Row {
  label: string;
  note?: string;
  cells: ReactNode[];
  /** Rows where these are all equal can be hidden. */
  values: unknown[];
}

const ROW = "max-md:grid max-md:grid-cols-[repeat(var(--people),minmax(9rem,1fr))]";
// Stays in view while the values below it scroll sideways.
const PINNED = "max-md:sticky max-md:left-4 max-md:block max-md:w-fit max-md:max-w-[70vw]";

function Table({ comparison, people }: { comparison: Comparison; people: Compared[] }) {
  const [onlyDifferences, setOnlyDifferences] = useState(false);
  const groups = rowsFor(people)
    .map((group) => ({
      ...group,
      rows: onlyDifferences
        ? group.rows.filter((row) => row.values.some((value) => value !== row.values[0]))
        : group.rows,
    }))
    .filter((group) => group.rows.length > 0);
  const ids = people.map((person) => person.id);
  return (
    <>
      <Checkbox
        checked={onlyDifferences}
        onChange={(event) => setOnlyDifferences(event.target.checked)}
      >
        Show only what differs
      </Checkbox>
      {/* Wide tables scroll on their own, so the page never does. Focus lets the keyboard scroll. */}
      <section
        aria-label={`Comparison for ${comparison.job_title}`}
        tabIndex={0}
        className="sheet overflow-x-auto"
      >
        {/*
          On a phone each criterion gets a line of its own, so that two people fit side by side.
          The roles keep it a table for screen readers when the rows are laid out as a grid.
        */}
        <table
          role="table"
          className="w-full table-fixed max-md:block"
          style={
            { "--people": people.length, minWidth: `${people.length * 9}rem` } as CSSProperties
          }
        >
          <thead role="rowgroup" className="max-md:block">
            <tr role="row" className={`bg-panel align-top ${ROW}`}>
              <td className="w-56 max-md:hidden" />
              {people.map((person) => (
                <th
                  key={person.id}
                  role="columnheader"
                  scope="col"
                  className="p-4 text-left font-normal"
                >
                  <span className="mb-2 block w-fit">
                    <Avatar name={person.full_name} tone={person.match.decision} />
                  </span>
                  <Link
                    to={`/candidates/${person.id}`}
                    className="text-lg font-semibold wrap-anywhere underline-offset-4 hover:underline"
                  >
                    {nameOf(person)}
                  </Link>
                  <p className="text-muted wrap-anywhere">
                    {person.latest_title ?? "No job title found"}
                  </p>
                  {people.length > 2 && (
                    <Link
                      to={compareAddress(
                        ids.filter((id) => id !== person.id),
                        comparison.job_id,
                      )}
                      aria-label={`Remove ${nameOf(person)} from the comparison`}
                      className="text-muted hover:text-ink inline-flex tap items-center text-sm underline"
                    >
                      Remove
                    </Link>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          {groups.map((group) => (
            <tbody key={group.title} role="rowgroup" className="max-md:block">
              <tr role="row" className={ROW}>
                <th
                  role="rowheader"
                  scope="rowgroup"
                  colSpan={people.length + 1}
                  className="border-line border-t px-4 pt-6 pb-2 text-left text-lg font-semibold max-md:col-span-full"
                >
                  <span className={PINNED}>{group.title}</span>
                </th>
              </tr>
              {group.rows.map((row, index) => (
                <tr key={index} role="row" className={`border-line border-t align-top ${ROW}`}>
                  <th
                    role="rowheader"
                    scope="row"
                    className="p-4 text-left font-medium wrap-anywhere max-md:col-span-full max-md:pb-0"
                  >
                    <div className={PINNED}>
                      {row.label}
                      {row.note && <p className="text-muted text-sm font-normal">{row.note}</p>}
                    </div>
                  </th>
                  {row.cells.map((cell, position) => (
                    <td key={people[position]!.id} role="cell" className="p-4 wrap-anywhere">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </section>
      {groups.length === 0 && <p>These candidates do not differ on anything this job asks for.</p>}
    </>
  );
}

function Share({ value }: { value: number }) {
  return (
    <>
      <p className="mb-1.5 font-semibold tabular-nums">{percent(value)}</p>
      <Meter share={value} />
    </>
  );
}

/** All scores use the same version of the job, so the checks are in the same order for everyone. */
function rowsFor(people: Compared[]): { title: string; rows: Row[] }[] {
  const matches = people.map((person) => person.match);
  const [first] = matches as [MatchDetail];

  const overall: Row[] = [
    {
      label: "Relevance to this job",
      values: matches.map((match) => percent(match.score)),
      cells: matches.map((match) => (
        <>
          <p className="text-action mb-1.5 text-2xl font-semibold tracking-tight">
            {percent(match.score)}
          </p>
          <Meter share={match.score} />
          <p className="text-muted mt-2 text-sm">{CONFIDENCE[match.confidence]}</p>
          <Link
            to={`/matches/${match.id}`}
            aria-label={`Explain the score of ${match.candidate_name ?? "this candidate"}`}
            className="text-action inline-flex tap items-center underline"
          >
            Explain
          </Link>
        </>
      )),
    },
  ];
  for (const name of COMPONENT_NAMES) {
    const { score, weight } = partOf(first, name);
    if (score === null || weight === 0) continue;
    const scores = matches.map((match) => partOf(match, name).score ?? 0);
    overall.push({
      label: COMPONENTS[name].label,
      note: `${percent(weight)} of the total`,
      values: scores.map(percent),
      cells: scores.map((score) => <Share value={score} />),
    });
  }

  const skills = (importance: "required" | "preferred"): Row[] =>
    first.skills.checks.flatMap((check, index) => {
      if (check.importance !== importance) return [];
      const found = matches.map((match) => match.skills.checks[index]!);
      return {
        label: check.requirement,
        values: found.map((item) => item.found !== null),
        cells: found.map((item) =>
          item.found ? (
            <>
              <p className="text-found font-medium">
                {item.found === check.requirement ? "Found" : `Found ${item.found}`}
              </p>
              {item.evidence && item.evidence !== item.found && (
                <p className="bg-panel mt-1.5 rounded-lg px-3 py-2 text-sm">{item.evidence}</p>
              )}
            </>
          ) : (
            <p className="text-muted">Not found in the resume</p>
          ),
        ),
      };
    });

  const experience: Row[] = first.experience.checks.map((check, index) => {
    const years = matches.map((match) => match.experience.checks[index]!.relevant_years);
    return {
      label: check.requirement,
      note: check.importance === "preferred" ? "Preferred" : undefined,
      values: years.map(formatYears),
      cells: years.map((value) => <p>{formatYears(value)} relevant</p>),
    };
  });
  experience.push({
    label: "All jobs together",
    note: "Not used for the score",
    values: people.map(formatExperience),
    cells: people.map((person) => <p>{formatExperience(person)}</p>),
  });

  const education: Row = {
    label: "Degrees",
    values: people.map((person) => person.degrees.join()),
    cells: people.map((person) =>
      person.degrees.length > 0 ? (
        <ul className="space-y-1">
          {person.degrees.map((degree, index) => (
            <li key={index}>{degree}</li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">None found</p>
      ),
    ),
  };
  return [
    { title: "Overall", rows: overall },
    { title: "Required skills", rows: skills("required") },
    { title: "Preferred skills", rows: skills("preferred") },
    { title: "Experience", rows: experience },
    { title: "Education", rows: [education] },
  ];
}
