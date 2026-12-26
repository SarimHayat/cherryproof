import { type DragEvent, useState } from "react";
import { useSearchParams } from "react-router";
import { Alert } from "@/components/Alert";
import { announce } from "@/components/Announcer";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { BoardDrawing, EmptyPage } from "@/components/EmptyPage";
import { LeaveGuard } from "@/components/LeaveGuard";
import { ListTabs } from "@/components/ListTabs";
import { LoadFailed, Loading } from "@/components/Loading";
import { SidePanel } from "@/components/SidePanel";
import { type HiringPerson, type Stage, useBoard, useChangeProgress } from "@/features/hiring/api";
import { PersonCard } from "@/features/hiring/PersonCard";
import { PersonPanel } from "@/features/hiring/PersonPanel";
import { ShareDialog } from "@/features/hiring/ShareDialog";
import { COLUMNS, STAGES } from "@/features/hiring/stages";
import type { Job } from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";
import { JobViews } from "@/features/jobs/JobViews";
import { nameOf } from "@/features/matching/format";

type Column = (typeof COLUMNS)[number];

export function HiringPage() {
  return <JobLoader>{(job) => <Hiring key={job.id} job={job} />}</JobLoader>;
}

/** Everyone on the shortlist, from the first contact to the first day. */
function Hiring({ job }: { job: Job }) {
  const [address, setAddress] = useSearchParams();
  const board = useBoard(job.id);
  const change = useChangeProgress(job.id);
  // Notes that were started and not saved, by candidate.
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [sharing, setSharing] = useState(false);
  const chosen = address.get("person");
  const out = address.get("list") === "out";

  /** The address with one part changed, so that "back" closes what was opened. */
  function changed(name: string, value: string) {
    const next = new URLSearchParams(address);
    if (value) next.set(name, value);
    else next.delete(name);
    return next;
  }
  const to = (person: HiringPerson) => ({
    search: changed("person", person.candidate_id).toString(),
  });

  const people = board.data?.people ?? [];
  const left = people.filter((person) => person.stage === "not_selected");
  return (
    <>
      <title>{`Hiring for ${job.title} | Cherryproof`}</title>
      <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-3">
        <div className="flex min-w-0 flex-wrap items-center gap-x-5 gap-y-3">
          <h1 className="min-w-0 text-2xl font-semibold tracking-tight wrap-anywhere">
            <span className="sr-only">Hiring for</span> {job.title}
          </h1>
          <JobViews jobId={job.id} />
        </div>
        <div className="flex flex-wrap gap-2">
          {(left.length > 0 || out) && (
            <ButtonLink
              to={{ search: changed("list", out ? "" : "out").toString() }}
              variant="outline"
            >
              {out ? "Back to the board" : `Not selected (${left.length})`}
            </ButtonLink>
          )}
          {people.length > left.length && !out && (
            <Button onClick={() => setSharing(true)}>Share shortlist</Button>
          )}
          {sharing && (
            <ShareDialog
              job={job}
              count={people.length - left.length}
              leavesOut={left.length > 0}
              onClose={() => setSharing(false)}
            />
          )}
        </div>
      </div>
      <LeaveGuard unsaved={Object.values(drafts).some((text) => text.trim())} />
      {change.isError && <Alert>{change.error.message}</Alert>}
      {board.isPending && <Loading what="the board" rows={5} />}
      {board.isError && <LoadFailed error={board.error} onRetry={board.refetch} />}
      {board.data && people.length === 0 && <Nobody job={job} />}
      {people.length > 0 && !out && (
        <Board
          people={people}
          to={to}
          onMove={(person, stage) =>
            change.mutate(
              { candidateId: person.candidate_id, stage },
              { onSuccess: () => announce(`${nameOf(person)} moved to ${STAGES[stage]}`) },
            )
          }
        />
      )}
      {people.length > 0 && out && (
        <section aria-labelledby="out">
          <h2 id="out" className="mb-3 text-lg font-semibold">
            Not selected
          </h2>
          {left.length === 0 && <p className="text-muted">Nobody is here.</p>}
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {left.map((person) => (
              <li key={person.candidate_id} className="min-w-0">
                <PersonCard person={person} to={to(person)} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {chosen && (
        <SidePanel
          label="Chosen person"
          onClose={() => setAddress(changed("person", ""), { preventScrollReset: true })}
        >
          <PersonPanel
            key={chosen}
            job={job}
            candidateId={chosen}
            draft={drafts[chosen] ?? ""}
            onDraft={(text) => setDrafts((all) => ({ ...all, [chosen]: text }))}
          />
        </SidePanel>
      )}
    </>
  );
}

function Nobody({ job }: { job: Job }) {
  return (
    <EmptyPage
      title="Nobody is on the shortlist yet"
      drawing={<BoardDrawing />}
      action={<ButtonLink to={`/jobs/${job.id}/matches`}>Open the ranking</ButtonLink>}
    >
      Press Shortlist next to someone in the ranking, and they appear here.
    </EmptyPage>
  );
}

interface BoardProps {
  people: HiringPerson[];
  to: (person: HiringPerson) => { search: string };
  onMove: (person: HiringPerson, stage: Stage) => void;
}

/** Five columns side by side. A screen without room for them shows one, with tabs above it. */
function Board({ people, to, onMove }: BoardProps) {
  const [address] = useSearchParams();
  const [dragged, setDragged] = useState<HiringPerson>();
  const [over, setOver] = useState<Column>();
  // Who was hired before is no news. Anyone who joins them while this is open is.
  const [hiredBefore] = useState(() =>
    people.filter(({ stage }) => stage === "hired").map(({ candidate_id }) => candidate_id),
  );
  const inColumn = (column: Column) => people.filter((person) => person.stage === column);
  const asked = COLUMNS.find((column) => column === address.get("stage"));
  const shown = asked ?? COLUMNS.find((column) => inColumn(column).length > 0) ?? COLUMNS[0];

  function tab(column: Column) {
    const next = new URLSearchParams(address);
    next.set("stage", column);
    return next.toString();
  }
  function drop(event: DragEvent, column: Column) {
    event.preventDefault();
    if (dragged && dragged.stage !== column) onMove(dragged, column);
    setDragged(undefined);
    setOver(undefined);
  }
  return (
    <div>
      <ListTabs
        label="Stages"
        className="mb-4 xl:hidden"
        chosen={shown}
        replace
        tabs={COLUMNS.map((column) => ({
          name: column,
          label: STAGES[column],
          count: inColumn(column).length,
          search: tab(column),
        }))}
      />
      <div className="grid gap-3 xl:min-h-[calc(100dvh-18rem)] xl:grid-cols-5 compact:xl:min-h-[calc(100dvh-12.7rem)]">
        {COLUMNS.map((column) => (
          <section
            key={column}
            aria-labelledby={`stage-${column}`}
            onDragOver={(event) => {
              if (!dragged) return;
              event.preventDefault();
              setOver(column);
            }}
            onDragLeave={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
                setOver(undefined);
              }
            }}
            onDrop={(event) => drop(event, column)}
            className={`xl:lane min-w-0 xl:rounded-[1.25rem] xl:p-2.5 ${shown === column ? "" : "max-xl:hidden"} ${over === column && dragged?.stage !== column ? "outline-leaf outline-2 outline-dashed" : ""}`}
          >
            <h2
              id={`stage-${column}`}
              className="flex justify-between px-1.5 pt-1 pb-3 font-semibold max-xl:sr-only"
            >
              {STAGES[column]}
              <span className="text-muted font-medium">{inColumn(column).length}</span>
            </h2>
            <ul className="grid gap-2.5 max-xl:md:grid-cols-2">
              {inColumn(column).map((person) => (
                <li
                  key={person.candidate_id}
                  draggable
                  onDragStart={(event) => {
                    event.dataTransfer.effectAllowed = "move";
                    // Firefox only starts dragging when there is something to carry.
                    event.dataTransfer.setData("text/plain", "");
                    setDragged(person);
                  }}
                  onDragEnd={() => {
                    setDragged(undefined);
                    setOver(undefined);
                  }}
                  className={`min-w-0 ${dragged?.candidate_id === person.candidate_id ? "opacity-50" : ""}`}
                >
                  <PersonCard
                    person={person}
                    to={to(person)}
                    justHired={!hiredBefore.includes(person.candidate_id)}
                  />
                </li>
              ))}
            </ul>
            {inColumn(column).length === 0 && (
              <p className="text-muted px-1.5 text-sm">Nobody here</p>
            )}
          </section>
        ))}
      </div>
    </div>
  );
}
