import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { TextField } from "@/components/TextField";
import { AnswerView } from "@/features/assistant/AnswerView";
import { type Choice, type Turn, useConversation } from "@/features/assistant/api";

const EXAMPLES = [
  "Find candidates with Python and SQL",
  "Who fits best for a job?",
  "Compare candidates for a job",
  "Which required skills are commonly missing?",
  "How are scores calculated?",
];

export function AssistantPage() {
  const { turns, ask, choose, busy, startAgain } = useConversation();
  const [question, setQuestion] = useState("");
  const newest = useRef<HTMLLIElement>(null);
  const last = turns.at(-1);
  const stage = last && `${last.id} ${last.answer || last.error ? "answered" : "asked"}`;
  const shown = useRef(stage);

  useEffect(() => {
    // After a question and after its answer, but not when coming back to an older conversation.
    if (stage && stage !== shown.current) newest.current?.scrollIntoView?.({ block: "start" });
    shown.current = stage;
  }, [stage]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || busy) return;
    ask(question.trim());
    setQuestion("");
  }

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <title>Assistant | Cherryproof</title>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1 basis-80">
          <h1 className="text-2xl font-semibold tracking-tight">Assistant</h1>
          <p className="text-muted mt-1">
            Ask about your candidates and jobs. Every answer is looked up in your records and links
            to them. It does not know the hiring board: for interviews and follow-ups, see the{" "}
            <Link to="/" className="underline">
              dashboard
            </Link>
            .
          </p>
        </div>
        {turns.length > 0 && (
          <Button variant="outline" disabled={busy} onClick={startAgain}>
            Start again
          </Button>
        )}
      </div>
      {turns.length === 0 && (
        <section aria-labelledby="examples">
          <h2 id="examples" className="mb-3 font-medium">
            Try one of these
          </h2>
          <ul className="flex flex-wrap gap-3">
            {EXAMPLES.map((example) => (
              <li key={example} className="max-w-full">
                <Button variant="outline" className="py-2 text-left" onClick={() => ask(example)}>
                  {example}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <div role="log" aria-label="Conversation">
        <ol className="space-y-10">
          {turns.map((turn, index) => (
            <li
              key={turn.id}
              ref={index === turns.length - 1 ? newest : undefined}
              className="scroll-mt-6 space-y-4"
            >
              <TurnView turn={turn} busy={busy} onAsk={ask} onChoose={choose} />
            </li>
          ))}
        </ol>
      </div>
      <div className="bg-canvas sticky bottom-0 -mx-2 px-2 pb-4">
        <form
          onSubmit={submit}
          className="bg-canvas shadow-lifted flex items-end gap-3 rounded-2xl p-4"
        >
          <div className="min-w-0 grow">
            <TextField
              label="Your question"
              value={question}
              maxLength={500}
              autoComplete="off"
              onChange={(event) => setQuestion(event.target.value)}
            />
          </div>
          <Button type="submit" busy={busy}>
            Ask
          </Button>
        </form>
      </div>
    </div>
  );
}

interface TurnViewProps {
  turn: Turn;
  busy: boolean;
  onAsk: (question: string) => void;
  onChoose: (turn: Turn, choice: Choice) => void;
}

function TurnView({ turn, busy, onAsk, onChoose }: TurnViewProps) {
  return (
    <>
      <h2 className="bg-deep text-on-deep ml-auto w-fit max-w-full rounded-2xl rounded-br-md px-4 py-2.5 wrap-anywhere">
        <span className="sr-only">You asked:</span> {turn.question}
      </h2>
      {turn.answer && (
        <AnswerView
          answer={turn.answer}
          busy={busy}
          onChoose={(choice) => onChoose(turn, choice)}
        />
      )}
      {turn.error && (
        <div className="space-y-3">
          <Alert>{turn.error}</Alert>
          <Button variant="outline" disabled={busy} onClick={() => onAsk(turn.question)}>
            Ask again
          </Button>
        </div>
      )}
      {!turn.answer && !turn.error && <p className="text-muted">Looking in your records</p>}
    </>
  );
}
