import { CalendarDays, Clock } from "lucide-react";
import type { HiringPerson } from "./api";
import { hereSince, hiredAfter, interviewTime, isOver, waitingDays } from "./stages";

const PILL =
  "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[0.8125rem] font-medium whitespace-nowrap";

/** What someone is waiting for: an interview, a sign of life, or nothing in particular. */
export function Timing({ person }: { person: HiringPerson }) {
  if (person.stage === "interview" && person.interview_at) {
    const over = isOver(person.interview_at);
    return (
      <p className={`${PILL} ${over ? "bg-caution text-caution-ink" : "bg-good text-good-ink"}`}>
        <CalendarDays aria-hidden className="size-3.5" />
        <span className="sr-only">Interview </span>
        <span className="first-letter:uppercase">
          {over && "was "}
          {interviewTime(person.interview_at)}
        </span>
      </p>
    );
  }
  if (person.stage === "hired") {
    return <p className="text-[0.8125rem] font-medium">{hiredAfter(person)}</p>;
  }
  const waiting = waitingDays(person);
  if (waiting) {
    return (
      <p className={`${PILL} bg-caution text-caution-ink`}>
        <Clock aria-hidden className="size-3.5" />
        Waiting {waiting} days
      </p>
    );
  }
  return <p className="text-muted text-[0.8125rem]">{hereSince(person)}</p>;
}
