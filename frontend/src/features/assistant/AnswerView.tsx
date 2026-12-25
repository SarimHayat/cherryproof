import { Check, Minus } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { toAddress } from "@/features/candidates/filters";
import { compareAddress } from "@/features/candidates/SelectionBar";
import type { Answer, AnswerRecord, Choice } from "./api";

interface AnswerViewProps {
  answer: Answer;
  busy: boolean;
  onChoose: (choice: Choice) => void;
}

export function AnswerView({ answer, busy, onChoose }: AnswerViewProps) {
  return (
    <div className="sheet settle space-y-4 rounded-tl-md p-5">
      <p className="wrap-anywhere">{answer.text}</p>
      {answer.choices.length > 0 && (
        <ul className="flex flex-wrap gap-3">
          {answer.choices.map((choice, index) => (
            <li key={index} className="max-w-full">
              <Button
                variant="outline"
                disabled={busy}
                className="max-w-full py-2 text-left"
                onClick={() => onChoose(choice)}
              >
                <span className="min-w-0 wrap-anywhere">
                  {choice.label}
                  {choice.detail && (
                    <span className="text-muted block text-sm font-normal">{choice.detail}</span>
                  )}
                </span>
              </Button>
            </li>
          ))}
        </ul>
      )}
      {answer.records.length > 0 && (
        <ul className="border-line divide-line divide-y border-y">
          {answer.records.map((record, index) => (
            <li key={index} className="py-4">
              <RecordView record={record} />
            </li>
          ))}
        </ul>
      )}
      <NextStep answer={answer} />
      {(answer.notes.length > 0 || answer.read_by_model) && (
        <ul className="text-muted space-y-1 text-sm">
          {answer.notes.map((note) => (
            <li key={note} className="wrap-anywhere">
              {note}
            </li>
          ))}
          {answer.read_by_model && (
            <li>
              Your language model helped to understand this question. Check that it was understood
              correctly. The answer itself comes from your records.
            </li>
          )}
        </ul>
      )}
    </div>
  );
}

const link = "underline decoration-control underline-offset-4 hover:decoration-ink";

function RecordView({ record }: { record: AnswerRecord }) {
  const address =
    (record.candidate_id && `/candidates/${record.candidate_id}`) ||
    (record.job_id && `/jobs/${record.job_id}`);
  return (
    <>
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h3 className="font-semibold wrap-anywhere">
          {address ? (
            <Link to={address} className={link}>
              {record.title}
            </Link>
          ) : (
            record.title
          )}
        </h3>
        {record.match_id && record.candidate_id && (
          <Link to={`/matches/${record.match_id}`} className={`text-sm ${link}`}>
            See the score <span className="sr-only">of {record.title}</span>
          </Link>
        )}
      </div>
      {record.detail && <p className="text-muted mt-0.5 wrap-anywhere">{record.detail}</p>}
      {record.facts.length > 0 && (
        <ul className="mt-3 space-y-2.5">
          {record.facts.map((fact, index) => (
            <li key={index}>
              <span
                className={`flex gap-2 wrap-anywhere ${fact.found === false ? "text-muted" : ""}`}
              >
                {fact.found && <Check aria-hidden className="text-found mt-1 size-4 shrink-0" />}
                {fact.found === false && <Minus aria-hidden className="mt-1 size-4 shrink-0" />}
                <span className="min-w-0">
                  {fact.text}
                  {fact.found === false && ": not found"}
                </span>
              </span>
              {fact.quote && (
                <blockquote className="bg-panel mt-1.5 ml-6 rounded-lg px-3 py-2 text-sm whitespace-pre-line wrap-anywhere">
                  {fact.quote}
                </blockquote>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Where to continue in the rest of the application. */
function NextStep({ answer }: { answer: Answer }) {
  const { intent, job_id: jobId, candidate_ids: people, search, records } = answer;
  if (intent === "hiring") {
    return (
      <div className="flex flex-wrap gap-3">
        <ButtonLink to="/" variant="outline">
          Open the dashboard
        </ButtonLink>
        {jobId && (
          <ButtonLink to={`/jobs/${jobId}/hiring`} variant="outline">
            Open the hiring board
          </ButtonLink>
        )}
      </div>
    );
  }
  if (records.length === 0) return null;
  if (intent === "find" && search) {
    const filters = toAddress({
      text: search.q,
      skills: search.skills,
      experience: "",
      job: search.job_id ?? "",
    });
    return (
      <ButtonLink to={`/candidates?${filters}`} variant="outline">
        Open in the candidate list
      </ButtonLink>
    );
  }
  if (intent === "compare" && jobId && people.length > 1) {
    return (
      <ButtonLink to={compareAddress(people, jobId)} variant="outline">
        Open the full comparison
      </ButtonLink>
    );
  }
  if (intent === "rank" && jobId) {
    return (
      <ButtonLink to={`/jobs/${jobId}/matches`} variant="outline">
        Open the ranking
      </ButtonLink>
    );
  }
  return null;
}
