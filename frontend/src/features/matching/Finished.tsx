import type { CSSProperties } from "react";
import { Avatar } from "@/components/Avatar";
import { ButtonLink } from "@/components/ButtonLink";
import { Cherry } from "@/components/Cherry";
import { type MatchList, useMatches } from "./api";
import { nameOf } from "./format";

interface FinishedProps {
  jobId: string;
  decisions: MatchList["decisions"];
  applicantsOnly: boolean;
  /** The last decision was made on this page, and not on an earlier visit. */
  justNow: boolean;
}

/** Takes the place of the list once there is nobody left to review. */
export function Finished({ jobId, decisions, applicantsOnly, justNow }: FinishedProps) {
  return (
    <div className="border-line order-3 flex flex-wrap items-center gap-x-8 gap-y-6 border-t px-5 py-8 sm:px-8">
      <Cherry className="h-28" draw={justNow} />
      <div className={`min-w-0 flex-1 basis-64 ${justNow ? "settle" : ""}`}>
        <p role="status">
          <span className="block text-xl font-semibold tracking-tight">
            Everyone {applicantsOnly ? "who applied " : ""}is reviewed
          </span>{" "}
          <span className="text-muted">{inWords(decisions)}</span>
        </p>
        {decisions.shortlist > 0 && (
          <>
            <Faces
              jobId={jobId}
              count={decisions.shortlist}
              applicantsOnly={applicantsOnly}
              justNow={justNow}
            />
            <ButtonLink to={`/jobs/${jobId}/hiring`}>Open the hiring board</ButtonLink>
          </>
        )}
      </div>
    </div>
  );
}

const SHOWN = 8;

interface FacesProps extends Omit<FinishedProps, "decisions"> {
  count: number;
}

/** The people on the shortlist. Their place is kept free while they load. */
function Faces({ jobId, count, applicantsOnly, justNow }: FacesProps) {
  const { data } = useMatches(jobId, 0, { decision: "shortlist", text: "", applicantsOnly });
  const more = count - SHOWN;
  return (
    <ul aria-label="Shortlisted" className="my-5 flex min-h-10 flex-wrap items-center gap-1.5">
      {data?.items.slice(0, SHOWN).map((person, index) => (
        <li
          key={person.id}
          title={nameOf(person)}
          className={justNow ? "land" : undefined}
          style={{ "--i": index } as CSSProperties}
        >
          <Avatar name={person.candidate_name} tone="shortlist" />
          <span className="sr-only">{nameOf(person)}</span>
        </li>
      ))}
      {data && more > 0 && <li className="text-muted pl-1">and {more} more</li>}
    </ul>
  );
}

/** Such as "3 shortlisted, 4 maybe, 5 no". */
function inWords(decisions: MatchList["decisions"]): string {
  const parts = [
    [decisions.shortlist, "shortlisted"],
    [decisions.maybe, "maybe"],
    [decisions.no, "no"],
  ] as const;
  return parts
    .filter(([count]) => count > 0)
    .map(([count, word]) => `${count} ${word}`)
    .join(", ");
}
