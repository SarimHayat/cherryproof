import { Check, Copy, Mail, MessageCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { OutsideLink } from "@/components/ButtonLink";
import { Choice } from "@/components/Choice";
import { Dialog } from "@/components/Dialog";
import { LoadFailed, Loading } from "@/components/Loading";
import { TextArea } from "@/components/TextArea";
import { TextField } from "@/components/TextField";
import { useSession } from "@/features/auth/session";
import { type HiringDetail, useAddNote, useChangeProgress } from "@/features/hiring/api";
import { STAGES } from "@/features/hiring/stages";
import type { Job } from "@/features/jobs/api";
import { nameOf } from "@/features/matching/format";
import { type Message, useMessages, type Wording } from "./api";
import { fillIn, inBrackets } from "./fill";
import { isAhead, moveAfter, noteFor, type Topic, TOPICS, USUAL, type Way } from "./kinds";
import { mailLink, whatsAppLink, whatsAppNumber } from "./links";

interface MessageDialogProps {
  job: Job;
  person: HiringDetail;
  onClose: () => void;
}

/** A message that is ready to send. Cherryproof only opens it in the recruiter's own programs. */
export function MessageDialog({ job, person, onClose }: MessageDialogProps) {
  const messages = useMessages();
  const [saving, setSaving] = useState(false);
  return (
    <Dialog wide title={`Message to ${nameOf(person)}`} busy={saving} onClose={onClose}>
      {messages.isPending && <Loading what="your messages" />}
      {messages.isError && <LoadFailed error={messages.error} onRetry={messages.refetch} />}
      {messages.data && (
        <Composer
          job={job}
          person={person}
          messages={messages.data.messages}
          onSaving={setSaving}
          onClose={onClose}
        />
      )}
    </Dialog>
  );
}

interface ComposerProps extends MessageDialogProps {
  messages: Message[];
  onSaving: (saving: boolean) => void;
}

function Composer({ job, person, messages, onSaving, onClose }: ComposerProps) {
  const { state } = useSession();
  const [topic, setTopic] = useState(USUAL[person.stage]);
  // What was changed here is kept while looking at another kind of message.
  const [changed, setChanged] = useState<Partial<Record<Topic, Wording>>>({});
  const [sent, setSent] = useState<Way>();
  const [copied, setCopied] = useState<boolean>();
  const field = useRef<HTMLTextAreaElement>(null);

  const planned = isAhead(person.interview_at);
  const kind = topic === "interview" && !planned ? "interview_no_date" : topic;
  const ready = messages.find((message) => message.kind === kind)!;
  const details = {
    name: person.candidate_name,
    job: job.title,
    interviewAt: planned ? person.interview_at : null,
    me: state.status === "signed-in" ? state.user.full_name : "",
  };
  const { subject, body } = changed[topic] ?? {
    subject: fillIn(ready.subject, details),
    body: fillIn(ready.body, details),
  };
  const open = [...new Set([...inBrackets(subject), ...inBrackets(body)])];
  const mail = person.email && mailLink(person.email, subject, body);
  const number = person.phone && whatsAppNumber(person.phone);

  function change(part: Partial<Wording>) {
    setChanged({ ...changed, [topic]: { subject, body, ...part } });
    setCopied(undefined);
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(body);
      setCopied(true);
    } catch {
      field.current?.select();
      setCopied(false);
    }
  }
  return (
    <div className="mt-4 space-y-4">
      <Choice
        label="Kind of message"
        options={TOPICS}
        value={topic}
        onChange={(next) => {
          setTopic(next);
          setSent(undefined);
          setCopied(undefined);
        }}
      />
      {kind === "interview_no_date" && (
        <p className="text-muted">
          {person.interview_at
            ? "The interview date has passed, so this asks which days are possible."
            : "There is no interview date yet, so this asks which days are possible."}
        </p>
      )}
      <TextField
        label="Subject"
        value={subject}
        onChange={(event) => change({ subject: event.target.value })}
      />
      <TextArea
        ref={field}
        label="Message"
        rows={10}
        // As tall as the text, so that a phone shows all of it.
        style={{ fieldSizing: "content", minHeight: "10rem", maxHeight: "24rem" }}
        value={body}
        onChange={(event) => change({ body: event.target.value })}
      />
      {open.length > 0 && (
        <p role="status" className="text-warning">
          Still to fill in: {open.join(", ")}
        </p>
      )}
      {(!sent || sent === "copy") && (
        <div className="grid grid-cols-2 gap-2 sm:flex sm:justify-end">
          <Button
            variant="outline"
            disabled={!body.trim()}
            className={`sm:mr-auto ${mail && number ? "" : "col-span-2"}`}
            onClick={async () => {
              await copy();
              setSent("copy");
            }}
          >
            {copied ? (
              <Check aria-hidden className="size-4.5 shrink-0" />
            ) : (
              <Copy aria-hidden className="size-4.5 shrink-0" />
            )}
            {copied ? "Copied" : "Copy"}
          </Button>
          {number && (
            <OutsideLink
              href={whatsAppLink(number, body)}
              variant={mail ? "outline" : "primary"}
              className={mail ? "max-sm:px-2" : "max-sm:order-first max-sm:col-span-2"}
              onClick={() => setSent("WhatsApp")}
            >
              <MessageCircle aria-hidden className="size-4.5 shrink-0" />
              WhatsApp
            </OutsideLink>
          )}
          {mail && (
            <OutsideLink
              href={mail.href}
              className="max-sm:order-first max-sm:col-span-2"
              onClick={() => {
                if (!mail.hasText) void copy();
                setSent("email");
              }}
            >
              <Mail aria-hidden className="size-4.5 shrink-0" />
              Open in email
            </OutsideLink>
          )}
        </div>
      )}
      <p role="status" className="sr-only">
        {copied && "The text is copied."}
      </p>
      {copied === false && (
        <Alert>
          The text could not be copied. It is selected above, so you can copy it yourself.
        </Alert>
      )}
      {sent ? (
        <Sent
          key={`${topic} ${sent}`}
          jobId={job.id}
          person={person}
          topic={topic}
          way={sent}
          pasted={sent === "email" && !!mail && !mail.hasText}
          onSaving={onSaving}
          onNo={() => setSent(undefined)}
          onDone={onClose}
        />
      ) : (
        <Help person={person} canMail={!!mail} canWhatsApp={!!number} />
      )}
    </div>
  );
}

interface HelpProps {
  person: HiringDetail;
  canMail: boolean;
  canWhatsApp: boolean;
}

function Help({ person, canMail, canWhatsApp }: HelpProps) {
  return (
    <div className="text-muted space-y-1.5 text-sm">
      {!canMail && <p>No email address was found in this resume.</p>}
      {!canWhatsApp && (
        <p className="wrap-anywhere">
          {person.phone
            ? `WhatsApp needs a number with its country code, such as +92. This resume has ${person.phone}.`
            : "No phone number was found, so WhatsApp is not possible."}
        </p>
      )}
      {(!canMail || !canWhatsApp) && (
        <p>
          <Link to={`/candidates/${person.candidate_id}/edit`} className="text-action underline">
            Change the contact details
          </Link>
        </p>
      )}
      <p>
        {canMail || canWhatsApp
          ? `You press send yourself, in your own ${[canMail && "email", canWhatsApp && "WhatsApp"].filter(Boolean).join(" or ")}. `
          : "Copy the text to send it in another way. "}
        <Link to="/settings/messages" className="text-action underline">
          Change the ready-made texts
        </Link>
      </p>
    </div>
  );
}

interface SentProps {
  jobId: string;
  person: HiringDetail;
  topic: Topic;
  way: Way;
  /** The text did not fit in the link, so the recruiter pastes it. */
  pasted: boolean;
  onSaving: (saving: boolean) => void;
  onNo: () => void;
  onDone: () => void;
}

/** What happens in an email program cannot be seen from here, so this asks. */
function Sent({ jobId, person, topic, way, pasted, onSaving, onNo, onDone }: SentProps) {
  const move = useChangeProgress(jobId);
  const note = useAddNote(jobId, person.candidate_id);
  // Decided once: the board changes as soon as the move is on its way.
  const [next] = useState(() => moveAfter(topic, person.stage));
  const box = useRef<HTMLDivElement>(null);
  const [failure, setFailure] = useState<string>();
  const [busy, setBusy] = useState<"move" | "note">();

  // The button that was pressed is gone, so the keyboard goes on from here.
  useEffect(() => {
    if (way !== "copy") box.current?.focus();
    box.current?.scrollIntoView?.({ block: "nearest" });
  }, [way]);

  async function save(how: "move" | "note") {
    setBusy(how);
    onSaving(true);
    setFailure(undefined);
    try {
      // The move comes first: doing it again after a failure changes nothing, a note would double.
      if (how === "move" && next) {
        await move.mutateAsync({ candidateId: person.candidate_id, stage: next });
      }
      await note.mutateAsync(noteFor(topic, way));
      onSaving(false);
      onDone();
    } catch (error) {
      onSaving(false);
      setBusy(undefined);
      setFailure((error as Error).message);
    }
  }
  return (
    <div
      ref={box}
      role="group"
      aria-labelledby="sent-question"
      aria-describedby="sent-help"
      tabIndex={-1}
      className="bg-chosen rounded-2xl p-4 outline-none"
    >
      <h3 id="sent-question" className="font-semibold">
        Did you send it?
      </h3>
      <p id="sent-help" className="text-muted mt-0.5 mb-3 text-sm">
        {way === "copy" && "Paste the text where you want to send it, then answer here."}
        {way === "WhatsApp" && "WhatsApp opens in another tab. Cherryproof cannot see what happens there."}
        {way === "email" &&
          (pasted
            ? "This text is too long to hand over to your email, so it was copied. Paste it into the new email."
            : "Your email opens in another window. If nothing opens, press No and copy the text.")}
      </p>
      <div className="flex flex-wrap gap-2">
        {next && (
          <Button busy={busy === "move"} disabled={!!busy} onClick={() => save("move")}>
            Yes, move to {STAGES[next]}
          </Button>
        )}
        <Button
          variant={next ? "outline" : "primary"}
          busy={busy === "note"}
          disabled={!!busy}
          onClick={() => save("note")}
        >
          {next ? "Yes, only note it" : "Yes, note it"}
        </Button>
        <Button variant="quiet" disabled={!!busy} onClick={onNo}>
          No
        </Button>
      </div>
      {failure && (
        <div className="mt-3">
          <Alert>{failure}</Alert>
        </div>
      )}
    </div>
  );
}
