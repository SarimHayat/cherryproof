import { ChevronLeft, Search } from "lucide-react";
import { type MouseEvent, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Checkbox } from "@/components/Checkbox";
import { LoadFailed, Loading } from "@/components/Loading";
import { Pages } from "@/components/Pages";
import { SelectionBar } from "@/features/candidates/SelectionBar";
import { useSelection } from "@/features/candidates/selection";
import type { Job } from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";
import {
  type MatchFilters,
  type MatchList,
  type MatchSummary,
  useMatches,
  useRunMatching,
} from "@/features/matching/api";
import { DecisionTag } from "@/features/matching/Decision";
import { DECISIONS, nameOf, percent } from "@/features/matching/format";
import { MatchPanel } from "@/features/matching/MatchPanel";
import { Meter } from "@/features/matching/Meter";

const TABS = { "": "All", none: "To review", ...DECISIONS };
type Tab = keyof typeof TABS;

export function MatchesPage() {
  return <JobLoader>{(job) => <Matches key={job.id} job={job} />}</JobLoader>;
}

/** The ranking on the left and one person on the right. A phone shows one of the two. */
function Matches({ job }: { job: Job }) {
  const [address, setAddress] = useSearchParams();
  const tab = address.get("list") ?? "";
  const filters: MatchFilters = {
    decision: Object.hasOwn(TABS, tab) ? (tab as Tab) : "",
    text: address.get("q") ?? "",
    applicantsOnly: address.has("applied"),
  };
  const page = Math.max(0, (Number.parseInt(address.get("page") ?? "1", 10) || 1) - 1);
  const matches = useMatches(job.id, page, filters);
  const selection = useSelection();
  const chosen = address.get("person");
  const shown = chosen ?? matches.data?.items[0]?.id;
  const list = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    // On a phone the person takes the place of the list, so start at the top of their details.
    if (chosen && list.current?.offsetParent === null) {
      window.scrollTo(0, 0);
      panel.current?.focus();
    }
  }, [chosen]);

  /** The address with some parts changed, so that "back" works and a list can be bookmarked. */
  function changed(parts: Record<string, string>) {
    const next = new URLSearchParams(address);
    for (const [name, value] of Object.entries(parts)) {
      if (value) next.set(name, value);
      else next.delete(name);
    }
    return next;
  }
  const show = (parts: Record<string, string>) =>
    setAddress(changed({ page: "", person: "", ...parts }), { preventScrollReset: true });

  const { data } = matches;
  const everyone = data ? Object.values(data.decisions).reduce((sum, count) => sum + count) : 0;
  return (
    <div className="lg:-my-6 lg:-mr-8 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] xl:grid-cols-[minmax(0,1fr)_25rem]">
      <title>{`Matches for ${job.title} | Symbolon`}</title>
      <div ref={list} className={`min-w-0 space-y-4 lg:py-6 lg:pr-6 ${chosen ? "max-lg:hidden" : ""}`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="min-w-0 text-2xl font-semibold tracking-tight wrap-anywhere">
            <span className="sr-only">Matches for</span>{" "}
            {job.title}
          </h1>
          <div className="flex flex-wrap gap-2">
            <ButtonLink to={`/jobs/${job.id}`} variant="outline">
              See job
            </ButtonLink>
            {data && data.candidates > 0 && <ButtonLink to="/resumes">Upload resumes</ButtonLink>}
          </div>
        </div>
        {matches.isPending && <Loading what="matches" />}
        {matches.isError && <LoadFailed error={matches.error} onRetry={matches.refetch} />}
        {data && (
          <>
            <RunPanel
              job={job}
              list={data}
              first={everyone === 0 && !filters.applicantsOnly}
              onDone={() => setAddress({})}
            />
            {(everyone > 0 || filters.applicantsOnly) && (
              <>
                <nav aria-label="Lists" className="border-line flex gap-3.5 overflow-x-auto border-b [scrollbar-width:none] sm:gap-5">
                  {(Object.keys(TABS) as Tab[]).map((name) => (
                    <Link
                      key={name}
                      to={{ search: changed({ list: name, page: "", person: "" }).toString() }}
                      preventScrollReset
                      aria-current={filters.decision === name}
                      className="text-muted hover:text-ink aria-[current=true]:border-action aria-[current=true]:text-ink tap inline-flex shrink-0 items-center gap-1.5 border-b-2 border-transparent aria-[current=true]:font-semibold focus-visible:-outline-offset-2"
                    >
                      {TABS[name]}{" "}
                      <span className="tabular-nums">
                        {name === "" ? everyone : data.decisions[name]}
                      </span>
                    </Link>
                  ))}
                </nav>
                <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
                  <SearchBox key={filters.text} text={filters.text} onSearch={(q) => show({ q })} />
                  {data.applicants > 0 && (
                    <Checkbox
                      checked={filters.applicantsOnly}
                      onChange={(event) => show({ applied: event.target.checked ? "yes" : "" })}
                    >
                      Only the {data.applicants} who applied
                    </Checkbox>
                  )}
                </div>
              </>
            )}
            {data.total > 0 && (
              <Ranking
                items={data.items}
                shown={shown}
                selection={selection}
                address={(person) => changed({ person })}
                onOpen={(person) => setAddress(changed({ person }), { preventScrollReset: true })}
              />
            )}
            {data.total === 0 && (everyone > 0 || filters.applicantsOnly) && (
              <p role="status" className="text-muted py-4">
                {everyone === 0
                  ? "None of the applicants have a score yet."
                  : filters.text
                    ? "Nobody on this list fits your search."
                    : "Nobody is on this list yet."}
              </p>
            )}
            <Pages
              page={page}
              total={data.total}
              onChange={(next) => setAddress(changed({ page: String(next + 1), person: "" }))}
            />
            <SelectionBar selection={selection} jobId={job.id} />
          </>
        )}
      </div>
      {shown && (
        <aside
          ref={panel}
          tabIndex={-1}
          aria-label="Chosen person"
          className={`border-line outline-none [scrollbar-width:thin] lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto lg:border-l lg:px-6 lg:py-6 ${chosen ? "" : "max-lg:hidden"}`}
        >
          <Link
            to={{ search: changed({ person: "" }).toString() }}
            className="text-action tap mb-3 inline-flex items-center gap-1 lg:hidden"
          >
            <ChevronLeft aria-hidden className="size-4.5" />
            Back to the list
          </Link>
          <MatchPanel
            key={shown}
            id={shown}
            // A decision can move someone to another list. They stay open until you choose another.
            onDecided={() =>
              setAddress(changed({ person: shown }), { replace: true, preventScrollReset: true })
            }
          />
        </aside>
      )}
    </div>
  );
}

function SearchBox({ text, onSearch }: { text: string; onSearch: (text: string) => void }) {
  const [value, setValue] = useState(text);
  return (
    <form
      role="search"
      className="relative min-w-0 grow basis-60"
      onSubmit={(event) => {
        event.preventDefault();
        onSearch(value.trim());
      }}
    >
      <Search aria-hidden className="text-muted absolute top-1/2 left-3 size-4 -translate-y-1/2" />
      <input
        type="search"
        name="q"
        aria-label="Search this list"
        placeholder="Name, job title, company or skill"
        maxLength={200}
        value={value}
        onChange={(event) => {
          setValue(event.target.value);
          // The cross in the field clears the search at once.
          if (event.target.value === "" && text) onSearch("");
        }}
        className="border-control bg-canvas tap placeholder:text-muted w-full rounded-lg border pr-3 pl-9"
      />
    </form>
  );
}

interface RunPanelProps {
  job: Job;
  list: MatchList;
  first: boolean;
  onDone: () => void;
}

function RunPanel({ job, list, first, onDone }: RunPanelProps) {
  const run = useRunMatching(job.id);
  if (list.candidates === 0) {
    return (
      <section className="border-control/60 max-w-xl rounded-lg border border-dashed p-6">
        <h2 className="text-lg font-semibold">Add some resumes first</h2>
        <p className="text-muted mt-1 mb-5">
          Symbolon compares the candidates it has read with this job.
        </p>
        <ButtonLink to="/resumes">Upload resumes</ButtonLink>
      </section>
    );
  }
  if (list.to_score === 0) return null;
  const people = `${list.to_score} ${list.to_score === 1 ? "candidate" : "candidates"}`;
  if (job.status !== "open") {
    return (
      <section className="bg-panel flex flex-wrap items-center justify-between gap-3 rounded-lg p-4">
        <p>
          {job.status === "draft"
            ? "Check the requirements and open this job, then you can match candidates."
            : `This job is closed. Reopen it to score ${people}.`}
        </p>
        <ButtonLink to={`/jobs/${job.id}`}>
          {job.status === "draft" ? "Check requirements" : "See job"}
        </ButtonLink>
      </section>
    );
  }
  return (
    <section className="bg-panel space-y-3 rounded-lg p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p>
          {first
            ? `${people} ready to compare with this job.`
            : `${people} not scored yet, or changed since the last score.`}
        </p>
        <Button busy={run.isPending} onClick={() => run.mutate(undefined, { onSuccess: onDone })}>
          {first ? "Match candidates" : "Update scores"}
        </Button>
      </div>
      {run.isPending && (
        <p role="status" className="text-muted">
          Comparing resumes. The first time after starting Symbolon can take up to a minute.
        </p>
      )}
      {run.isError && <Alert>{run.error.message}</Alert>}
    </section>
  );
}

interface RankingProps {
  items: MatchSummary[];
  shown?: string;
  selection: ReturnType<typeof useSelection>;
  address: (person: string) => URLSearchParams;
  onOpen: (person: string) => void;
}

function Ranking({ items, shown, selection, address, onOpen }: RankingProps) {
  const HEAD = "text-muted px-2 pb-2 font-normal";
  return (
    <table className="w-full">
      <thead className="text-left text-sm">
        <tr>
          <th scope="col" className={`w-9 ${HEAD}`}>
            <span className="sr-only">Select</span>
          </th>
          <th scope="col" className={HEAD}>
            Name
          </th>
          <th scope="col" className={HEAD}>
            Fit
          </th>
          <th scope="col" className={`max-xl:hidden ${HEAD}`}>
            Required skills
          </th>
          <th scope="col" className={HEAD}>
            Decision
          </th>
        </tr>
      </thead>
      <tbody>
        {items.map((match) => (
          <Row
            key={match.id}
            match={match}
            open={match.id === shown}
            selected={selection.has(match.candidate_id)}
            onSelect={() => selection.toggle(match.candidate_id)}
            to={address(match.id).toString()}
            onOpen={() => onOpen(match.id)}
          />
        ))}
      </tbody>
    </table>
  );
}

interface RowProps {
  match: MatchSummary;
  open: boolean;
  selected: boolean;
  onSelect: () => void;
  to: string;
  onOpen: () => void;
}

function Row({ match, open, selected, onSelect, to, onOpen }: RowProps) {
  function click(event: MouseEvent) {
    // The whole row opens the person. The link and the checkbox already do their own work.
    if (!(event.target as Element).closest("a, label")) onOpen();
  }
  return (
    <tr
      onClick={click}
      className={`border-line cursor-pointer border-t ${open ? "lg:bg-chosen max-lg:hover:bg-panel" : "hover:bg-panel"}`}
    >
      <td className="px-2">
        <Checkbox
          aria-label={`Select ${nameOf(match)}`}
          checked={selected}
          onChange={onSelect}
        />
      </td>
      <td className="px-2 py-2">
        <Link
          to={{ search: to }}
          preventScrollReset
          aria-current={open}
          className="font-semibold wrap-anywhere"
        >
          {nameOf(match)}
        </Link>
        <p className="text-muted text-sm wrap-anywhere">
          {match.latest_title ?? "No job title found"}
          {match.applied && ", applied"}
        </p>
        {match.is_outdated && <p className="text-warning text-sm">Out of date</p>}
      </td>
      <td className="px-2">
        <div className="flex items-center gap-2.5">
          <span className="w-10 font-semibold tabular-nums">{percent(match.score)}</span>
          <div className="w-18 max-xl:hidden">
            <Meter share={match.score} />
          </div>
        </div>
      </td>
      <td className="text-muted px-2 max-xl:hidden">
        {match.required_skills > 0
          ? `${match.required_skills_found} of ${match.required_skills}`
          : "None asked for"}
      </td>
      <td className="px-2">
        <DecisionTag decision={match.decision} />
      </td>
    </tr>
  );
}
