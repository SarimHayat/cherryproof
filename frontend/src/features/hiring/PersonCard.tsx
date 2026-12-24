import { CalendarDays, Clock } from "lucide-react";
import { Link, type To } from "react-router";
import { Avatar } from "@/components/Avatar";
import { nameOf, percent } from "@/features/matching/format";
import type { HiringPerson } from "./api";
import { hereSince, shortMoment, waitingDays } from "./stages";

interface PersonCardProps {
  person: HiringPerson;
  to: To;
}

/** One person on the board: who they are, the newest note, and what they are waiting for. */
export function PersonCard({ person, to }: PersonCardProps) {
  return (
    <article className="bg-canvas border-line hover:border-action/60 relative rounded-2xl border p-3 transition-colors">
      <div className="flex items-center gap-2.5">
        <Avatar name={person.candidate_name} />
        <div className="min-w-0 grow">
          <h3>
            <Link
              to={to}
              preventScrollReset
              draggable={false}
              className="block leading-snug font-semibold wrap-anywhere after:absolute after:inset-0 after:rounded-2xl"
            >
              {nameOf(person)}
            </Link>
          </h3>
          <p className="text-muted truncate text-sm">
            {person.latest_title ?? "No job title found"}
          </p>
        </div>
        {person.score !== null && (
          <p className="font-semibold tabular-nums">
            {percent(person.score)}
            <span className="sr-only"> fit</span>
          </p>
        )}
      </div>
      {person.latest_note && (
        <p className="mt-2.5 line-clamp-2 text-sm wrap-anywhere">{person.latest_note}</p>
      )}
      <div className="mt-2.5 text-[0.8125rem]">
        <Timing person={person} />
      </div>
    </article>
  );
}

const PILL =
  "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-medium whitespace-nowrap";

function Timing({ person }: { person: HiringPerson }) {
  if (person.stage === "interview" && person.interview_at) {
    const over = new Date(person.interview_at) < new Date();
    return (
      <p className={`${PILL} ${over ? "bg-caution text-caution-ink" : "bg-good text-good-ink"}`}>
        <CalendarDays aria-hidden className="size-3.5" />
        <span className="sr-only">{over ? "Interview was on" : "Interview on"} </span>
        {over && <span aria-hidden>Was </span>}
        {shortMoment(person.interview_at)}
      </p>
    );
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
  return <p className="text-muted">{hereSince(person)}</p>;
}
