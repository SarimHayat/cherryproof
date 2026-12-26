import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { type MouseEvent, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { PAGE_SIZE } from "@/api/client";
import { Alert } from "@/components/Alert";
import { announce } from "@/components/Announcer";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Avatar } from "@/components/Avatar";
import { Checkbox } from "@/components/Checkbox";
import { ListTabs } from "@/components/ListTabs";
import { LoadFailed, Loading } from "@/components/Loading";
import { Pages } from "@/components/Pages";
import { useKeys } from "@/components/useKeys";
import { SelectionBar } from "@/features/candidates/SelectionBar";
import { useSelection } from "@/features/candidates/selection";
import type { Job } from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";
import { JobViews } from "@/features/jobs/JobViews";
import {
  type MatchFilters,
  type MatchList,
  type MatchSummary,
  useMatches,
  usePrepareMatch,
  useRunMatching,
} from "@/features/matching/api";
import { DecisionTag } from "@/features/matching/Decision";
import { DecideTogether } from "@/features/matching/DecideTogether";
import { DECISIONS, nameOf, percent } from "@/features/matching/format";
import { useKeysSetting } from "@/features/matching/keys";
import { MatchPanel } from "@/features/matching/MatchPanel";
import { Meter } from "@/features/matching/Meter";
import { Pips } from "@/features/matching/Pips";
import { Standing } from "@/features/matching/Standing";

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

  // Someone who was just decided about can leave the list. The next person then has their place.
  const people = matches.data?.items ?? [];
  const index = people.findIndex((match) => match.id === shown);
  const [place, setPlace] = useState(0);
  if (index >= 0 && index !== place) setPlace(index);
  const previous = people[index < 0 ? place - 1 : index - 1]?.id;
  const next = people[index < 0 ? place : index + 1]?.id;
  usePrepareMatch(next);
  const [keys, setKeys] = useKeysSetting();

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

  const open = (person: string) => setAddress(changed({ person }), { preventScrollReset: true });

  function step(person: string) {
    open(person);
    document.getElementById(`person-${person}`)?.scrollIntoView?.({ block: "nearest" });
    const at = people.findIndex((match) => match.id === person);
    announce(`${nameOf(people[at]!)}, ${page * PAGE_SIZE + at + 1} of ${matches.data!.total}`);
  }
  const goTo = (person?: string) => () => {
    // On a phone the list hides the person, and then there is nobody to go on from.
    const visible = panel.current?.checkVisibility?.() ?? true;
    if (person && visible) step(person);
  };
  useKeys({ ArrowLeft: goTo(previous), ArrowRight: goTo(next) }, keys);

  const { data } = matches;
  const everyone = data ? Object.values(data.decisions).reduce((sum, count) => sum + count) : 0;
  const allReviewed = everyone > 0 && filters.decision === "none" && !filters.text;
  return (
    <div
      data-fill
      className="lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-5 xl:grid-cols-[minmax(0,1fr)_27rem] 2xl:grid-cols-[minmax(0,1fr)_31rem] fill:min-h-0 fill:grow fill:grid-rows-[minmax(0,1fr)]"
    >
      <title>{`Ranking for ${job.title} | Cherryproof`}</title>
      <div
        ref={list}
        // The small space on every side keeps the focus rings from being cut off.
        className={`min-w-0 space-y-4 compact:space-y-3 fill:-m-1 fill:flex fill:min-h-0 fill:flex-col fill:gap-3 fill:space-y-0 fill:overflow-y-auto fill:p-1 ${chosen ? "max-lg:hidden" : ""}`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-x-5 gap-y-3">
            <h1 className="min-w-0 text-2xl font-semibold tracking-tight wrap-anywhere">
              <span className="sr-only">Ranking for</span> {job.title}
            </h1>
            <JobViews jobId={job.id} />
          </div>
          {data && data.candidates > 0 && (
            <ButtonLink to="/resumes" variant="outline">
              Upload resumes
            </ButtonLink>
          )}
        </div>
        {matches.isPending && <Loading what="the ranking" rows={8} />}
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
              <div
                className="sheet flex flex-col overflow-hidden"
                style={{ minHeight: leastHeight(data.items.length) }}
              >
                {/* The picture stands between the two, or below both where they share a row. */}
                <div className="contents compact:flex compact:shrink-0 compact:flex-wrap compact:items-center">
                  <ListTabs
                    label="Lists"
                    className="m-3 shrink-0 sm:m-4 compact:mt-3 compact:mr-0 compact:mb-2 compact:ml-3 compact:max-w-[calc(100%-1.5rem)]"
                    chosen={filters.decision}
                    tabs={(Object.keys(TABS) as Tab[]).map((name) => ({
                      name,
                      label: TABS[name],
                      count: name === "" ? everyone : data.decisions[name],
                      search: changed({ list: name, page: "", person: "" }).toString(),
                    }))}
                  />
                  <div className="order-2 flex flex-wrap items-center gap-x-5 gap-y-1 px-5 pt-3 pb-3 compact:grow compact:basis-96 compact:flex-nowrap compact:gap-x-2.5 compact:pr-3.5 compact:pb-2 compact:pl-3">
                    <SearchBox
                      key={filters.text}
                      text={filters.text}
                      onSearch={(q) => show({ q })}
                    />
                    {data.applicants > 0 && (
                      <Checkbox
                        className="compact:whitespace-nowrap"
                        checked={filters.applicantsOnly}
                        onChange={(event) => show({ applied: event.target.checked ? "yes" : "" })}
                      >
                        Only the {data.applicants} who applied
                      </Checkbox>
                    )}
                  </div>
                </div>
                {data.total > 1 && data.items.length > 0 && (
                  <div className="order-1 shrink-0">
                    <Standing items={data.items} total={data.total} shown={shown} onOpen={open} />
                  </div>
                )}
                {data.total > 0 && (
                  <Ranking
                    // Another list, search or page starts at the top.
                    key={`${filters.decision} ${filters.applicantsOnly} ${page} ${filters.text}`}
                    items={data.items}
                    // Said about everyone, it would tell nothing.
                    showApplied={!filters.applicantsOnly && data.applicants < data.candidates}
                    shown={shown}
                    selection={selection}
                    address={(person) => changed({ person })}
                    onOpen={open}
                  />
                )}
                {data.total === 0 && allReviewed && (
                  <div className="border-line order-3 flex flex-wrap items-center justify-between gap-x-5 gap-y-4 border-t px-5 py-8">
                    <p role="status">
                      <span className="font-semibold">
                        Everyone {filters.applicantsOnly ? "who applied " : ""}is reviewed:
                      </span>{" "}
                      {inWords(data.decisions)}.
                    </p>
                    {data.decisions.shortlist > 0 && (
                      <ButtonLink to={`/jobs/${job.id}/hiring`}>Open the hiring board</ButtonLink>
                    )}
                  </div>
                )}
                {data.total === 0 && !allReviewed && (
                  <p role="status" className="text-muted border-line order-3 border-t px-5 py-8">
                    {everyone === 0
                      ? "None of the applicants have a score yet."
                      : filters.text
                        ? "Nobody on this list fits your search."
                        : "Nobody is on this list yet."}
                  </p>
                )}
              </div>
            )}
            <Pages
              page={page}
              total={data.total}
              onChange={(next) => setAddress(changed({ page: String(next + 1), person: "" }))}
            />
            <SelectionBar
              selection={selection}
              jobId={job.id}
              actions={(done) => (
                <DecideTogether jobId={job.id} candidateIds={selection.ids} onDone={done} />
              )}
            />
          </>
        )}
      </div>
      {shown && (
        <aside
          ref={panel}
          tabIndex={-1}
          aria-label="Chosen person"
          className={`outline-none lg:sticky lg:top-4 lg:flex lg:max-h-[calc(100dvh-2rem)] lg:flex-col lg:self-start fill:static fill:max-h-full fill:min-h-0 ${chosen ? "" : "max-lg:hidden"}`}
        >
          <Link
            to={{ search: changed({ person: "" }).toString() }}
            className="text-link tap mb-1 inline-flex items-center gap-1 lg:hidden"
          >
            <ChevronLeft aria-hidden className="size-4.5" />
            Back to the list
          </Link>
          {(previous || next) && (
            <div className="mb-4 flex min-h-11 shrink-0 items-center justify-between gap-2 compact:mb-3">
              <p className="text-muted text-sm tabular-nums">
                {index >= 0 && data && `${page * PAGE_SIZE + index + 1} of ${data.total}`}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  disabled={!previous}
                  onClick={() => previous && step(previous)}
                >
                  <ChevronLeft aria-hidden className="-ml-1 size-4.5" />
                  Previous
                </Button>
                <Button variant="outline" disabled={!next} onClick={() => next && step(next)}>
                  Next
                  <ChevronRight aria-hidden className="-mr-1 size-4.5" />
                </Button>
              </div>
            </div>
          )}
          <MatchPanel
            key={shown}
            id={shown}
            job={job}
            keys={keys}
            onKeys={setKeys}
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

/** Room for the picture and the first people. On a lower screen the whole left side scrolls. */
function leastHeight(people: number): string | undefined {
  return people > 1 ? `${9 + 3.25 * Math.min(people, 3)}rem` : undefined;
}

/** Such as "3 shortlisted, 4 maybe, 5 no". */
function inWords(decisions: MatchList["decisions"]): string {
  const parts = [
    [decisions.shortlist, "shortlisted"],
    [decisions.maybe, "maybe"],
    [decisions.no, "no"],
  ] as const;
  return parts
    .filter(([count]) => count > 0)
    .map(([count, word]) => `${count} ${word}`)
    .join(", ");
}

function SearchBox({ text, onSearch }: { text: string; onSearch: (text: string) => void }) {
  const [value, setValue] = useState(text);
  return (
    <form
      role="search"
      className="relative min-w-0 grow basis-60 compact:basis-0"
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
        className="border-field-line bg-field tap placeholder:text-muted w-full rounded-xl border pr-3 pl-9 compact:pr-1 compact:pl-8 compact:placeholder:text-sm"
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
      <section className="sheet max-w-xl p-6">
        <h2 className="text-lg font-semibold">Add some resumes first</h2>
        <p className="text-muted mt-1 mb-5">
          Cherryproof compares the candidates it has read with this job.
        </p>
        <ButtonLink to="/resumes">Upload resumes</ButtonLink>
      </section>
    );
  }
  if (list.to_score === 0) return null;
  const people = `${list.to_score} ${list.to_score === 1 ? "candidate" : "candidates"}`;
  if (job.status !== "open") {
    return (
      <section className="sheet flex flex-wrap items-center justify-between gap-3 p-5">
        <p>
          {job.status === "draft"
            ? "Check the requirements and open this job for matching. Then you can match candidates."
            : `This job is closed. Reopen it to score ${people}.`}
        </p>
        <ButtonLink to={`/jobs/${job.id}`}>
          {job.status === "draft" ? "Check requirements" : "See job"}
        </ButtonLink>
      </section>
    );
  }
  return (
    <section className="sheet space-y-3 p-5">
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
          Comparing resumes. The first time after starting Cherryproof can take up to a minute.
        </p>
      )}
      {run.isError && <Alert>{run.error.message}</Alert>}
    </section>
  );
}

interface RankingProps {
  items: MatchSummary[];
  showApplied: boolean;
  shown?: string;
  selection: ReturnType<typeof useSelection>;
  address: (person: string) => URLSearchParams;
  onOpen: (person: string) => void;
}

function Ranking({ items, showApplied, shown, selection, address, onOpen }: RankingProps) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Where the list scrolls by itself, it follows the person: also after "back" or a click above.
    if (!box.current || box.current.scrollHeight <= box.current.clientHeight) return;
    document.getElementById(`person-${shown}`)?.scrollIntoView({ block: "nearest" });
  }, [shown]);
  const HEAD = "text-muted px-2 py-2 font-normal compact:py-1";
  return (
    <div
      ref={box}
      className="order-3 [scrollbar-color:var(--color-control)_transparent] [scrollbar-width:thin] fill:min-h-0 fill:scroll-pt-8 fill:overflow-y-auto"
    >
      <table className="w-full">
        <thead className="text-left text-sm fill:sticky fill:top-0 fill:z-10 fill:bg-canvas fill:shadow-[0_1px_0_var(--color-line)]">
          <tr>
            <th scope="col" className={`w-12 pl-5! ${HEAD}`}>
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
              showApplied={showApplied}
              open={match.id === shown}
              selected={selection.has(match.candidate_id)}
              onSelect={() => selection.toggle(match.candidate_id)}
              to={address(match.id).toString()}
              onOpen={() => onOpen(match.id)}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface RowProps {
  match: MatchSummary;
  showApplied: boolean;
  open: boolean;
  selected: boolean;
  onSelect: () => void;
  to: string;
  onOpen: () => void;
}

function Row({ match, showApplied, open, selected, onSelect, to, onOpen }: RowProps) {
  function click(event: MouseEvent) {
    // The whole row opens the person. The link and the checkbox already do their own work.
    if (!(event.target as Element).closest("a, label")) onOpen();
  }
  return (
    <tr
      id={`person-${match.id}`}
      onClick={click}
      className={`border-line cursor-pointer border-t transition-colors ${open ? "lg:bg-chosen max-lg:hover:bg-panel" : "hover:bg-panel"}`}
    >
      <td className="pr-2 pl-5">
        <Checkbox aria-label={`Select ${nameOf(match)}`} checked={selected} onChange={onSelect} />
      </td>
      <td className="px-2 py-2.5 compact:py-1.25">
        <div className="flex items-center gap-3">
          <span className={`max-sm:hidden compact:*:size-8.5 ${open && !match.decision ? "lg:*:bg-canvas" : ""}`}>
            <Avatar name={match.candidate_name} tone={match.decision} />
          </span>
          <div className="min-w-0">
            <Link
              to={{ search: to }}
              preventScrollReset
              aria-current={open}
              className="text-base font-semibold wrap-anywhere"
            >
              {nameOf(match)}
            </Link>
            <p className="text-muted text-sm wrap-anywhere compact:leading-5">
              {match.latest_title ?? "No job title found"}
              {showApplied && match.applied && ", applied"}
            </p>
            {match.is_outdated && <p className="text-warning text-sm">Out of date</p>}
          </div>
        </div>
      </td>
      <td className="px-2">
        <div className="flex items-center gap-2.5">
          <span className="w-12 text-lg font-semibold">{percent(match.score)}</span>
          <div className="w-18 max-xl:hidden">
            <Meter share={match.score} />
          </div>
        </div>
      </td>
      <td className="text-muted px-2 max-xl:hidden">
        {match.required_skills > 0 ? (
          <span className="flex items-center gap-2.5 tabular-nums">
            <Pips found={match.required_skills_found} of={match.required_skills} />
            {`${match.required_skills_found} of ${match.required_skills}`}
          </span>
        ) : (
          "None asked for"
        )}
      </td>
      <td className="pr-5 pl-2">
        <DecisionTag decision={match.decision} />
      </td>
    </tr>
  );
}
