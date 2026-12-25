import { Check, ChevronRight, Minus } from "lucide-react";
import { Link } from "react-router";
import { Avatar } from "@/components/Avatar";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { toAddress } from "@/features/candidates/filters";
import { compareAddress } from "@/features/candidates/SelectionBar";
import { Meter } from "@/features/matching/Meter";
import type { Answer, AnswerRecord, Choice } from "./api";

interface AnswerViewProps {
  answer: Answer;
  busy: boolean;
  onChoose: (choice: Choice) => void;
}

/** What was found, one low row for each record, with the lines of the resume that show it. */
export function AnswerView({ answer, busy, onChoose }: AnswerViewProps) {
  const { records, choices, notes } = answer;
  return (
    <div className="sheet settle @container space-y-3 rounded-tl-md px-5 py-4 compact:py-3">
      <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-1">
        <p className={`min-w-0 wrap-anywhere ${records.length > 0 ? "font-semibold" : ""}`}>
          {answer.text}
        </p>
        <NextStep answer={answer} />
      </div>
      {choices.length > 0 && (
        <ul className="flex flex-wrap gap-2.5">
          {choices.map((choice, index) => (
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
      {records.length > 0 && (
        <ul className="divide-line border-line -mx-5 divide-y border-t px-5">
          {records.map((record, index) => (
            <RecordRow key={index} record={record} />
          ))}
        </ul>
      )}
      {(notes.length > 0 || answer.read_by_model) && (
        <ul
          className={`text-muted space-y-0.5 text-sm ${records.length > 0 ? "border-line -mx-5 border-t px-5 pt-3" : ""}`}
        >
          {notes.map((note) => (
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

/** Who or what it is on the left, and what shows it on the right. A narrow answer stacks them. */
function RecordRow({ record }: { record: AnswerRecord }) {
  const { title, detail, share, facts, candidate_id: person, match_id: match } = record;
  const address =
    (person && `/candidates/${person}`) || (record.job_id && `/jobs/${record.job_id}`);
  const about = (
    <>
      {detail && <p className="text-muted text-sm wrap-anywhere">{detail}</p>}
      {typeof share === "number" && (
        <div className="mt-1.5 max-w-40">
          <Meter share={share} />
        </div>
      )}
    </>
  );
  // A name with one number needs no list of facts, so the number stands in its place.
  const short = facts.length === 0 && !person;
  return (
    <li
      className={`relative -mx-5 flex items-start gap-3 px-5 py-3 compact:py-2.5 ${address ? "hover:bg-panel transition-colors" : ""}`}
    >
      <div className="grid min-w-0 grow gap-x-5 gap-y-2 @2xl:grid-cols-[18rem_minmax(0,1fr)_auto]">
        <div className="flex min-w-0 gap-3">
          {person && <Avatar name={title} />}
          <div className="min-w-0 grow">
            <h3 className="font-semibold wrap-anywhere">
              {address ? (
                <Link to={address} className="after:absolute after:inset-0">
                  {title}
                </Link>
              ) : (
                title
              )}
            </h3>
            {!short && about}
          </div>
        </div>
        <div className="min-w-0">
          {short && about}
          {facts.length > 0 && (
            <ul className="space-y-1">
              {facts.map((fact, index) => (
                <FactLine key={index} fact={fact} />
              ))}
            </ul>
          )}
        </div>
        {match && person && (
          <Link
            to={`/matches/${match}`}
            className="text-action relative z-10 inline-flex min-h-6 w-fit items-center self-start text-sm underline"
          >
            See the score <span className="sr-only">of {title}</span>
          </Link>
        )}
      </div>
      {address && <ChevronRight aria-hidden className="text-muted mt-1 size-4.5 shrink-0" />}
    </li>
  );
}

/** A skill stands on one line with its proof. Longer facts have the words of the resume below. */
function FactLine({ fact }: { fact: AnswerRecord["facts"][number] }) {
  const { text, quote, found } = fact;
  if (typeof found !== "boolean") {
    return (
      <li className="wrap-anywhere">
        {text}
        {quote && (
          <blockquote className="bg-panel mt-1 rounded-lg px-3 py-1.5 text-sm whitespace-pre-line">
            {quote}
          </blockquote>
        )}
      </li>
    );
  }
  return (
    <li className={`flex gap-2 ${found ? "" : "text-muted"}`}>
      {found ? (
        <Check aria-hidden className="text-found mt-1 size-4 shrink-0" />
      ) : (
        <Minus aria-hidden className="mt-1 size-4 shrink-0" />
      )}
      <div className="min-w-0 wrap-anywhere">
        <span className={found ? "mr-2 font-medium" : ""}>
          {text}
          {!found && ": not found"}
        </span>
        {quote && <blockquote className="text-muted inline">{quote}</blockquote>}
      </div>
    </li>
  );
}

/** Where to continue in the rest of the application. */
function NextStep({ answer }: { answer: Answer }) {
  const { intent, job_id: jobId, candidate_ids: people, search, records } = answer;
  if (intent === "hiring") {
    return (
      <div className="flex flex-wrap gap-2.5">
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
