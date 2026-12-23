import { useState } from "react";
import { Link } from "react-router";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { type CandidateSummary, PAGE_SIZE, useCandidates } from "@/features/candidates/api";
import { formatExperience } from "@/features/candidates/format";

const SHOWN_SKILLS = 6;

export function CandidatesPage() {
  const [page, setPage] = useState(0);
  const candidates = useCandidates(page);
  return (
    <>
      <title>Candidates | TalentMatch</title>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold tracking-tight">Candidates</h1>
        <ButtonLink to="/resumes">Upload resumes</ButtonLink>
      </div>
      {candidates.isPending && <Loading what="candidates" />}
      {candidates.isError && (
        <LoadFailed error={candidates.error} onRetry={candidates.refetch} />
      )}
      {candidates.data?.total === 0 && (
        <p className="text-muted max-w-xl">
          No candidates yet. Upload resumes, and each one that can be read becomes a candidate.
        </p>
      )}
      {candidates.data && candidates.data.total > 0 && (
        <>
          <ul className="border-line divide-line divide-y rounded-2xl border">
            {candidates.data.items.map((candidate) => (
              <CandidateRow key={candidate.id} candidate={candidate} />
            ))}
          </ul>
          <Pages page={page} total={candidates.data.total} onChange={setPage} />
        </>
      )}
    </>
  );
}

function CandidateRow({ candidate }: { candidate: CandidateSummary }) {
  const role = [candidate.latest_title, candidate.latest_company].filter(Boolean).join(", ");
  const more = candidate.skills.length - SHOWN_SKILLS;
  return (
    <li className="hover:bg-panel relative grid gap-x-6 gap-y-2 p-4 md:grid-cols-[2fr_3fr_12rem] md:items-center">
      <div className="min-w-0">
        <Link
          to={`/candidates/${candidate.id}`}
          className="text-lg font-semibold wrap-anywhere after:absolute after:inset-0"
        >
          {candidate.full_name ?? "Name not found"}
        </Link>
        <p className="text-muted wrap-anywhere">{role || "No job found"}</p>
      </div>
      <p className="text-muted">
        {candidate.skills.slice(0, SHOWN_SKILLS).join(", ") || "No skills found"}
        {more > 0 && ` and ${more} more`}
      </p>
      <p className="tabular-nums md:text-right">
        {formatExperience(candidate)}
      </p>
    </li>
  );
}

interface PagesProps {
  page: number;
  total: number;
  onChange: (page: number) => void;
}

function Pages({ page, total, onChange }: PagesProps) {
  const last = Math.ceil(total / PAGE_SIZE) - 1;
  if (last < 1) return null;
  return (
    <nav aria-label="Pages" className="flex items-center gap-4">
      <Button variant="outline" disabled={page === 0} onClick={() => onChange(page - 1)}>
        Previous
      </Button>
      <span className="tabular-nums">
        Page {page + 1} of {last + 1}
      </span>
      <Button variant="outline" disabled={page >= last} onClick={() => onChange(page + 1)}>
        Next
      </Button>
    </nav>
  );
}
