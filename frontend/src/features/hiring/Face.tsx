import { Avatar } from "@/components/Avatar";
import { CherryCheck } from "@/components/Cherry";
import type { HiringPerson } from "./api";

interface FaceProps {
  person: HiringPerson;
  large?: boolean;
  /** They were hired while this page was open, and not before. */
  justHired: boolean;
}

/** Initials in a circle, with the check mark of the logo for someone who is hired. */
export function Face({ person, large = false, justHired }: FaceProps) {
  const size = large ? "large" : "medium";
  if (person.stage !== "hired") return <Avatar name={person.candidate_name} size={size} />;
  return (
    <span className="relative shrink-0">
      <Avatar name={person.candidate_name} size={size} tone="shortlist" />
      <CherryCheck
        draw={justHired}
        className={`absolute -top-2 ${large ? "-right-2 h-7" : "-right-1.5 h-5"}`}
      />
    </span>
  );
}
