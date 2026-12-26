import { Link, type To } from "react-router";
import { nameOf, percent } from "@/features/matching/format";
import type { HiringPerson } from "./api";
import { Face } from "./Face";
import { Timing } from "./Timing";

interface PersonCardProps {
  person: HiringPerson;
  to: To;
  justHired?: boolean;
}

/** One person on the board: who they are, the newest note, and what they are waiting for. */
export function PersonCard({ person, to, justHired = false }: PersonCardProps) {
  return (
    <article
      className={`tile relative rounded-2xl border p-3 transition-colors ${person.stage === "hired" ? "border-spark" : "border-card-line hover:border-leaf/60"}`}
    >
      <div className="flex items-center gap-2.5">
        <Face person={person} justHired={justHired} />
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
          <p className="text-muted line-clamp-2 text-sm wrap-anywhere">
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
      <div className="mt-2.5">
        <Timing person={person} />
      </div>
    </article>
  );
}
