import { useId, useState } from "react";
import { Link } from "react-router";
import { Avatar } from "@/components/Avatar";
import { Button } from "@/components/Button";
import { LoadFailed } from "@/components/Loading";
import { nameOf } from "@/features/matching/format";
import type { AgendaPerson, useAgenda } from "./api";
import { AHEAD, agenda, PATIENCE, STAGES } from "./stages";
import { Timing } from "./Timing";

/** What needs attention on the boards of all jobs. Takes no space when nothing does. */
export function Today({ query }: { query: ReturnType<typeof useAgenda> }) {
  const { data, error, refetch } = query;
  if (error) return <LoadFailed error={error} onRetry={refetch} />;
  const { interviews, followUps } = agenda(data?.people ?? []);
  if (interviews.length + followUps.length === 0) return null;
  const both = interviews.length > 0 && followUps.length > 0;
  return (
    <div className={`grid items-start gap-4 compact:gap-3 ${both ? "lg:grid-cols-2" : ""}`}>
      <People
        title="Interviews"
        about={`In the next ${AHEAD} days`}
        people={interviews}
        line={(person) => person.job_title}
      />
      <People
        title="Time to follow up"
        about={`The interview is over, or nothing happened for more than ${PATIENCE} days`}
        people={followUps}
        line={(person) => `${STAGES[person.stage]} for ${person.job_title}`}
      />
    </div>
  );
}

const SHOWN = 5;

interface PeopleProps {
  title: string;
  about: string;
  people: AgendaPerson[];
  line: (person: AgendaPerson) => string;
}

function People({ title, about, people, line }: PeopleProps) {
  const id = useId();
  const [all, setAll] = useState(false);
  if (people.length === 0) return null;
  const more = people.length - SHOWN;
  return (
    <section aria-labelledby={id} className="sheet @container min-w-0 p-5 sm:p-6 compact:px-4.5 compact:py-4">
      <h2 id={id} className="text-lg font-semibold">
        {title}
      </h2>
      <p className="text-muted text-sm">{about}</p>
      <ul className="-mx-3 mt-2 -mb-2">
        {people.slice(0, all ? undefined : SHOWN).map((person) => (
          <li
            key={`${person.job_id} ${person.candidate_id}`}
            className="hover:bg-raised relative flex items-center gap-3 rounded-2xl px-3 py-2.5 transition-colors"
          >
            <Avatar name={person.candidate_name} />
            <div className="flex min-w-0 grow flex-wrap items-center justify-between gap-x-3 gap-y-1.5 @sm:flex-nowrap">
              <div className="min-w-0 basis-full @sm:basis-auto">
                <Link
                  to={`/jobs/${person.job_id}/hiring?stage=${person.stage}&person=${person.candidate_id}`}
                  className="font-medium wrap-anywhere after:absolute after:inset-0 after:rounded-2xl"
                >
                  {nameOf(person)}
                </Link>
                <p className="text-muted text-sm wrap-anywhere">{line(person)}</p>
              </div>
              <div className="shrink-0">
                <Timing person={person} />
              </div>
            </div>
          </li>
        ))}
      </ul>
      {more > 0 && (
        <Button variant="outline" className="mt-5 w-full" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show ${more} more`}
        </Button>
      )}
    </section>
  );
}
