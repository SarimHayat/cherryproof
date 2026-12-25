import { useEffect, useRef } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { AnswerView } from "@/features/assistant/AnswerView";
import { type Choice, type Turn, useConversation } from "@/features/assistant/api";
import { nextQuestions } from "@/features/assistant/next";
import { QuestionBox } from "@/features/assistant/QuestionBox";
import { Starters } from "@/features/assistant/Starters";
import { useCandidateSkills } from "@/features/candidates/api";
import { type JobSummary, useJobOptions } from "@/features/jobs/api";

export function AssistantPage() {
  const { turns, ask, choose, busy, startAgain } = useConversation();
  const skills = useCandidateSkills();
  const jobs = useJobOptions();
  const field = useRef<HTMLInputElement>(null);
  const newest = useRef<HTMLLIElement>(null);
  const last = turns.at(-1);
  const stage = last && `${last.id} ${last.answer || last.error ? "answered" : "asked"}`;
  const shown = useRef(stage);

  useEffect(() => {
    // After a question and after its answer, but not when coming back to an older conversation.
    if (stage && stage !== shown.current) {
      newest.current?.scrollIntoView?.({ block: "start" });
      // A pressed ready question is gone now, so the keyboard goes on from what it asked.
      if (document.activeElement === document.body) newest.current?.focus({ preventScroll: true });
    }
    shown.current = stage;
  }, [stage]);

  const loaded = !skills.isPending && !jobs.isPending;
  const known = {
    skills: [...(skills.data ?? [])]
      .sort((a, b) => b.candidates - a.candidates)
      .map((skill) => skill.name),
    job: jobToAskAbout(jobs.data?.items ?? [])?.title,
  };
  const next = busy ? [] : nextQuestions(turns, known);
  const started = turns.length > 0;
  return (
    <div
      data-tall
      className={`mx-auto flex w-full grow flex-col ${started ? "max-w-232" : "max-w-208 lg:pt-[8dvh]"}`}
    >
      <title>Assistant | Cherryproof</title>
      {started ? (
        <div className="mb-3 flex items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight">Assistant</h1>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => {
              startAgain();
              field.current?.focus();
            }}
          >
            Start again
          </Button>
        </div>
      ) : (
        <div className="mb-5 sm:text-center">
          <h1 className="text-3xl font-semibold tracking-tight">What do you want to know?</h1>
          <p className="text-muted mt-1">
            Every answer is looked up in your own candidates and jobs, with links to them.
          </p>
        </div>
      )}
      <div role="log" aria-label="Conversation">
        <ol className="space-y-8 compact:space-y-6">
          {turns.map((turn, index) => (
            <li
              key={turn.id}
              ref={index === turns.length - 1 ? newest : undefined}
              tabIndex={-1}
              className="scroll-mt-4 space-y-3 outline-none"
            >
              <TurnView turn={turn} busy={busy} onAsk={ask} onChoose={choose} />
            </li>
          ))}
        </ol>
      </div>
      {/* The same box at the start and in the conversation, so that typing goes on in it. */}
      <div className={started ? "bg-canvas sticky bottom-0 z-10 -mx-1 mt-auto px-1 pt-3 pb-3" : "mb-4"}>
        {next.length > 0 && (
          <ul
            aria-label="Questions to ask next"
            className="edge-fade mb-3 flex gap-2 overflow-x-auto [scrollbar-width:none]"
          >
            {next.map((question) => (
              <li key={question} className="shrink-0">
                <button
                  type="button"
                  onClick={() => ask(question)}
                  className="bg-panel hover:bg-raised tap rounded-full px-4 text-sm transition-colors focus-visible:-outline-offset-2"
                >
                  {question}
                </button>
              </li>
            ))}
          </ul>
        )}
        <QuestionBox ref={field} busy={busy} onAsk={ask} />
      </div>
      {!started && (
        <>
          <Starters skills={loaded ? known.skills : undefined} job={known.job} onAsk={ask} />
          <p className="text-muted mt-5 text-sm sm:text-center">
            Interviews and follow-ups are on the{" "}
            <Link to="/" className="underline">
              dashboard
            </Link>
            . The assistant cannot see the hiring board.
          </p>
        </>
      )}
    </div>
  );
}

/** An open job where people have scores, or the best there is. */
function jobToAskAbout(jobs: JobSummary[]): JobSummary | undefined {
  const open = jobs.filter((job) => job.status === "open");
  const scored = ({ decisions }: JobSummary) => Object.values(decisions).some((count) => count > 0);
  return open.find(scored) ?? open[0] ?? jobs[0];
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
      <h2 className="bg-deep text-on-deep ml-auto w-fit max-w-full rounded-2xl rounded-br-md px-4 py-2 wrap-anywhere">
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
