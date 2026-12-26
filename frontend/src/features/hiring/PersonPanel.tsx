import { CalendarDays, FileText, MessageCircle, Phone } from "lucide-react";
import { type FormEvent, type MouseEvent, type ReactNode, useId, useRef, useState } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { announce } from "@/components/Announcer";
import { Button } from "@/components/Button";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { LoadFailed, Loading } from "@/components/Loading";
import { formatDay } from "@/features/candidates/format";
import type { Job } from "@/features/jobs/api";
import { nameOf, percent } from "@/features/matching/format";
import { MessageDialog } from "@/features/messages/MessageDialog";
import {
  type HiringDetail,
  type HiringEntry,
  type Stage,
  useAddNote,
  useChangeProgress,
  useDeleteNote,
  useHiringPerson,
} from "./api";
import { Face } from "./Face";
import { COLUMNS, fieldValue, longMoment, stageBefore, STAGES } from "./stages";

interface PersonPanelProps {
  job: Job;
  candidateId: string;
  /** A note that was started but not saved. The page keeps it when this panel closes. */
  draft: string;
  onDraft: (text: string) => void;
}

/** One person on the board: how to reach them, where they are, and everything written down. */
export function PersonPanel({ job, candidateId, draft, onDraft }: PersonPanelProps) {
  const person = useHiringPerson(job.id, candidateId);
  if (person.isPending) return <Loading what="this person" />;
  if (person.isError) {
    return (
      <div className="pt-14">
        <LoadFailed error={person.error} onRetry={person.refetch} />
      </div>
    );
  }
  const { data } = person;
  return (
    <div className="space-y-5">
      <Header person={data} />
      <Contact job={job} person={data} />
      <Progress jobId={job.id} person={data} />
      <Notes jobId={job.id} person={data} draft={draft} onDraft={onDraft} />
    </div>
  );
}

function Header({ person }: { person: HiringDetail }) {
  const [before] = useState(person.stage);
  return (
    <div className="flex items-center gap-3.5 pr-14">
      <Face person={person} large justHired={before !== "hired"} />
      <div className="min-w-0">
        <h2 className="text-xl leading-tight font-semibold tracking-tight wrap-anywhere">
          <Link to={`/candidates/${person.candidate_id}`} className="hover:text-link">
            {nameOf(person)}
          </Link>
        </h2>
        <p className="text-muted mt-0.5 wrap-anywhere">
          {person.latest_title ?? "No job title found"}
          {person.match_id && person.score !== null && (
            <>
              ,{" "}
              <Link to={`/matches/${person.match_id}`} className="text-link underline">
                {percent(person.score)} fit
              </Link>
            </>
          )}
        </p>
      </div>
    </div>
  );
}

const CONTACT =
  "tap rimmed bg-field border-button-line hover:border-leaf hover:text-link inline-flex grow basis-24 items-center justify-center gap-2 rounded-xl border px-3 font-semibold transition-colors";

function Contact({ job, person }: { job: Job; person: HiringDetail }) {
  const [writing, setWriting] = useState(false);
  const { email, phone, resume_id: resume } = person;
  const missing = [!email && "email address", !phone && "phone number"].filter(Boolean);
  return (
    <div>
      <div className="flex flex-wrap gap-2.5">
        <button type="button" onClick={() => setWriting(true)} className={CONTACT}>
          <MessageCircle aria-hidden className="size-4.5" />
          Message
        </button>
        {writing && <MessageDialog job={job} person={person} onClose={() => setWriting(false)} />}
        {phone && (
          <a href={`tel:${phone.replace(/[^\d+]/g, "")}`} title={phone} className={CONTACT}>
            <Phone aria-hidden className="size-4.5" />
            Call
          </a>
        )}
        {resume && (
          <Link to={`/resumes/${resume}`} className={CONTACT}>
            <FileText aria-hidden className="size-4.5" />
            Resume
          </Link>
        )}
      </div>
      {(email || phone) && (
        <p className="text-muted mt-2 text-sm wrap-anywhere">
          {[email, phone].filter(Boolean).join(", ")}
        </p>
      )}
      {missing.length > 0 && (
        <p className="text-muted mt-2 text-sm">No {missing.join(" or ")} was found.</p>
      )}
    </div>
  );
}

function Progress({ jobId, person }: { jobId: string; person: HiringDetail }) {
  const change = useChangeProgress(jobId);
  const id = useId();
  const { stage } = person;
  const place = COLUMNS.findIndex((column) => column === stage);
  const next = place >= 0 ? COLUMNS[place + 1] : stageBefore(person);
  const move = (to: Stage) =>
    change.mutate(
      { candidateId: person.candidate_id, stage: to },
      { onSuccess: () => announce(`Moved to ${STAGES[to]}`) },
    );
  // The button names another stage at once, so the second half of a double click would move them on.
  const press = (to: Stage) => (event: MouseEvent) => {
    if (event.detail < 2 && !change.isPending) move(to);
  };
  return (
    <section aria-label="Stage" className="space-y-3">
      <div aria-hidden className="grid grid-cols-5 gap-1.5">
        {COLUMNS.map((column, index) => (
          <span
            key={column}
            className={`h-2.5 rounded-full forced-colors:border ${index <= place ? "hatched bg-leaf forced-colors:bg-[Highlight]" : "bg-bar"}`}
          />
        ))}
      </div>
      <div className="flex items-center justify-between gap-3">
        <label htmlFor={id} className="font-semibold">
          Stage
        </label>
        <select
          id={id}
          value={stage}
          onChange={(event) => move(event.target.value as Stage)}
          className="bg-field border-field-line tap picker rounded-xl border pl-3"
        >
          {Object.entries(STAGES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      {stage === "interview" && (
        <Interview
          at={person.interview_at}
          onChange={(at) =>
            change.mutate({ candidateId: person.candidate_id, interview_at: at })
          }
        />
      )}
      <div className="flex flex-wrap gap-2.5">
        {next && (
          <Button className="grow" onClick={press(next)}>
            {place >= 0 ? `Move to ${STAGES[next]}` : `Put back in ${STAGES[next]}`}
          </Button>
        )}
        {place >= 0 && stage !== "hired" && (
          <Button variant="outline" onClick={press("not_selected")}>
            Not selected
          </Button>
        )}
      </div>
      {change.isError && <Alert>{change.error.message}</Alert>}
    </section>
  );
}

interface InterviewProps {
  at: string | null;
  onChange: (at: string | null) => void;
}

function Interview({ at, onChange }: InterviewProps) {
  const [editing, setEditing] = useState<boolean>();
  if (!editing) {
    return (
      <div className="flex items-center gap-2.5">
        <CalendarDays aria-hidden className="size-4.5 shrink-0" />
        <p className="grow">{at ? longMoment(at) : "No interview date yet"}</p>
        <Button
          variant="quiet"
          className="-mr-4"
          // Once the form has closed, the keyboard goes on from here.
          autoFocus={editing === false}
          onClick={() => setEditing(true)}
        >
          {at ? "Change" : "Set a date"}
          {at && <span className="sr-only"> the interview date</span>}
        </Button>
      </div>
    );
  }
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = new FormData(event.currentTarget).get("at") as string;
    setEditing(false);
    onChange(new Date(value).toISOString());
  }
  return (
    <form onSubmit={save} className="bg-panel space-y-3 rounded-2xl p-3.5">
      <label className="block font-medium">
        Interview date and time
        <input
          type="datetime-local"
          name="at"
          required
          autoFocus
          min="2000-01-01T00:00"
          max="2099-12-31T23:59"
          defaultValue={at ? fieldValue(at) : ""}
          className="bg-field border-field-line tap mt-1.5 w-full rounded-xl border px-3 font-normal"
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <Button type="submit">Save date</Button>
        <Button variant="quiet" onClick={() => setEditing(false)}>
          Cancel
        </Button>
        {at && (
          <Button
            variant="quiet"
            onClick={() => {
              setEditing(false);
              onChange(null);
            }}
          >
            Remove date
          </Button>
        )}
      </div>
    </form>
  );
}

interface NotesProps {
  jobId: string;
  person: HiringDetail;
  draft: string;
  onDraft: (text: string) => void;
}

function Notes({ jobId, person, draft, onDraft }: NotesProps) {
  const add = useAddNote(jobId, person.candidate_id);
  const id = useId();
  const field = useRef<HTMLTextAreaElement>(null);
  function save(event: FormEvent) {
    event.preventDefault();
    if (!draft.trim()) return;
    add.mutate(draft, {
      onSuccess: () => {
        onDraft("");
        field.current?.focus(); // the button that was pressed goes away
      },
    });
  }
  return (
    <section>
      <form onSubmit={save}>
        <h3 className="mb-2 text-base font-semibold">
          <label htmlFor={id}>Notes</label>
        </h3>
        <textarea
          ref={field}
          id={id}
          rows={2}
          maxLength={2000}
          placeholder="What should you remember about this person?"
          value={draft}
          readOnly={add.isPending}
          onChange={(event) => onDraft(event.target.value)}
          className="border-field-line bg-field block w-full rounded-xl border px-3 py-2"
        />
        {add.isError && (
          <div className="mt-2.5">
            <Alert>{add.error.message}</Alert>
          </div>
        )}
        {draft.trim() && (
          <Button type="submit" variant="outline" busy={add.isPending} className="mt-2.5">
            Save note
          </Button>
        )}
      </form>
      <ol className="mt-5">
        {person.entries.map((entry) => (
          <Entry key={entry.id} at={entry.created_at} move={!entry.note}>
            {entry.note ? (
              <Note jobId={jobId} candidateId={person.candidate_id} entry={entry} />
            ) : (
              <p>Moved to {STAGES[entry.stage!]}</p>
            )}
          </Entry>
        ))}
        <Entry at={person.shortlisted_at} move>
          <p>Put on the shortlist</p>
        </Entry>
      </ol>
    </section>
  );
}

interface EntryProps {
  at: string;
  move: boolean;
  children: ReactNode;
}

function Entry({ at, move, children }: EntryProps) {
  return (
    <li className="group/entry relative pb-4 pl-6">
      <span
        aria-hidden
        className="bg-line absolute top-5 -bottom-1 left-[0.4375rem] w-px group-last/entry:hidden"
      />
      <span
        aria-hidden
        className={`absolute top-1.5 left-[0.1875rem] size-2.5 rounded-full border-2 ${move ? "border-control" : "border-leaf bg-leaf"}`}
      />
      {children}
      <p className="text-muted text-sm">
        <time dateTime={at} title={longMoment(at)}>
          {formatDay(at)}
        </time>
      </p>
    </li>
  );
}

interface NoteProps {
  jobId: string;
  candidateId: string;
  entry: HiringEntry;
}

function Note({ jobId, candidateId, entry }: NoteProps) {
  const remove = useDeleteNote(jobId, candidateId);
  const [asking, setAsking] = useState(false);
  return (
    <div className="flex items-start gap-2">
      <p className="min-w-0 grow whitespace-pre-line wrap-anywhere">{entry.note}</p>
      <button
        type="button"
        aria-label={`Delete the note “${entry.note!.slice(0, 40)}”`}
        onClick={() => setAsking(true)}
        className="text-muted hover:text-danger text-sm underline pointer-coarse:-my-2.5 pointer-coarse:min-h-11 pointer-coarse:px-2"
      >
        Delete
      </button>
      {asking && (
        <ConfirmDialog
          title="Delete this note?"
          confirmLabel="Delete note"
          busy={remove.isPending}
          error={remove.error?.message}
          onConfirm={() => remove.mutate(entry.id)}
          onClose={() => setAsking(false)}
        >
          <p className="whitespace-pre-line wrap-anywhere">{entry.note}</p>
          <p>This cannot be undone.</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
