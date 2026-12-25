import { type FormEvent, useRef, useState } from "react";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { Choice } from "@/components/Choice";
import { LeaveGuard } from "@/components/LeaveGuard";
import { LoadFailed, Loading } from "@/components/Loading";
import { TextArea } from "@/components/TextArea";
import { TextField } from "@/components/TextField";
import {
  type Message,
  type MessageKind,
  useMessages,
  useSaveMessage,
  type Wording,
} from "@/features/messages/api";
import { unknownWords, WORDS } from "@/features/messages/fill";

const KINDS: Record<MessageKind, string> = {
  first_contact: "First contact",
  interview: "Interview",
  interview_no_date: "Interview, no date yet",
  offer: "Offer",
  rejection: "Rejection",
};

export function MessagesPage() {
  const messages = useMessages();
  return (
    <>
      <title>Your messages | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Your messages</h1>
      <p className="text-muted max-w-2xl">
        These texts are ready when you write to someone on a hiring board. Change them once, and
        they stay that way. Cherryproof never sends them itself.
      </p>
      {messages.isPending && <Loading what="your messages" />}
      {messages.isError && <LoadFailed error={messages.error} onRetry={messages.refetch} />}
      {messages.data && <TextsForm messages={messages.data.messages} />}
    </>
  );
}

const same = (one: Wording, other: Wording) =>
  one.subject === other.subject && one.body === other.body;

function TextsForm({ messages }: { messages: Message[] }) {
  const save = useSaveMessage();
  const [kind, setKind] = useState<MessageKind>("first_contact");
  const [changed, setChanged] = useState<Partial<Record<MessageKind, Wording>>>({});
  const [saved, setSaved] = useState(false);
  const lastField = useRef<HTMLInputElement | HTMLTextAreaElement>(null);
  const bodyField = useRef<HTMLTextAreaElement>(null);

  const message = messages.find((one) => one.kind === kind)!;
  const { subject, body } = changed[kind] ?? message;
  const unsaved = messages.filter((one) => changed[one.kind] && !same(changed[one.kind]!, one));
  const elsewhere = unsaved.filter((one) => one.kind !== kind);
  const unknown = [...new Set([...unknownWords(subject), ...unknownWords(body)])];
  const empty = !subject.trim() || !body.trim();

  function change(part: Partial<Wording>) {
    setChanged({ ...changed, [kind]: { subject, body, ...part } });
    setSaved(false);
    save.reset();
  }
  /** Puts a word where the cursor was last. */
  function insert(word: string) {
    const field = lastField.current ?? bodyField.current!;
    field.setRangeText(word, field.selectionStart ?? 0, field.selectionEnd ?? 0, "end");
    change(field === bodyField.current ? { body: field.value } : { subject: field.value });
    field.focus();
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    if (empty) return;
    save.mutate(
      { kind, subject, body },
      {
        onSuccess: () => {
          setChanged((all) => ({ ...all, [kind]: undefined }));
          setSaved(true);
        },
      },
    );
  }
  return (
    <form onSubmit={submit} className="sheet max-w-3xl space-y-5 p-5 sm:p-7">
      <LeaveGuard unsaved={unsaved.length > 0 && !save.isPending} />
      <Choice
        label="Kind of message"
        options={KINDS}
        value={kind}
        onChange={(next) => {
          setKind(next);
          setSaved(false);
          save.reset();
          lastField.current = null;
        }}
      />
      <TextField
        label="Subject"
        value={subject}
        maxLength={200}
        readOnly={save.isPending}
        error={subject.trim() ? undefined : "Write a subject."}
        onFocus={(event) => (lastField.current = event.currentTarget)}
        onChange={(event) => change({ subject: event.target.value })}
      />
      <TextArea
        ref={bodyField}
        label="Message"
        rows={12}
        value={body}
        maxLength={2000}
        readOnly={save.isPending}
        error={body.trim() ? undefined : "Write a message."}
        onFocus={(event) => (lastField.current = event.currentTarget)}
        onChange={(event) => change({ body: event.target.value })}
      />
      <div>
        <p id="words" className="text-muted text-sm">
          Cherryproof fills these in for each person. Press one to put it in your text.
        </p>
        <div role="group" aria-labelledby="words" className="mt-2 flex flex-wrap gap-2">
          {WORDS.map((word) => (
            <button
              key={word}
              type="button"
              disabled={save.isPending}
              onClick={() => insert(word)}
              className="bg-badge text-good-ink enabled:hover:bg-good tap rounded-lg px-2.5 text-sm font-semibold transition-colors"
            >
              {word}
            </button>
          ))}
        </div>
      </div>
      {unknown.length > 0 && (
        <p role="status" className="text-warning">
          Cherryproof cannot fill in {unknown.join(", ")}. You will have to do that in each message.
        </p>
      )}
      {save.isError && <Alert>{save.error.message}</Alert>}
      {saved && (
        <p role="status" className="text-found font-medium">
          Text saved.
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={save.isPending} disabled={empty}>
          Save text
        </Button>
        {!same({ subject, body }, message.original) && (
          <Button variant="outline" disabled={save.isPending} onClick={() => change(message.original)}>
            Use the original text
          </Button>
        )}
      </div>
      {elsewhere.length > 0 && (
        <p className="text-muted text-sm">
          Not saved yet: {elsewhere.map((one) => KINDS[one.kind]).join(", ")}
        </p>
      )}
    </form>
  );
}
