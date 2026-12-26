import { ChevronRight } from "lucide-react";
import { Link, useLocation, useSearchParams } from "react-router";
import { Avatar } from "@/components/Avatar";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Checkbox } from "@/components/Checkbox";
import { EmptyPage, PeopleDrawing } from "@/components/EmptyPage";
import { LoadFailed, Loading } from "@/components/Loading";
import { Pages } from "@/components/Pages";
import { type CandidateSummary, useCandidates } from "@/features/candidates/api";
import { FilterBar } from "@/features/candidates/FilterBar";
import { type Filters, readFilters, toAddress, toQuery } from "@/features/candidates/filters";
import { formatExperience } from "@/features/candidates/format";
import { SelectionBar } from "@/features/candidates/SelectionBar";
import { useSelection } from "@/features/candidates/selection";

const SHOWN_SKILLS = 6;

export function CandidatesPage() {
  const [address, setAddress] = useSearchParams();
  const filters = readFilters(address);
  const page = Math.max(0, (Number.parseInt(address.get("page") ?? "1", 10) || 1) - 1);
  const candidates = useCandidates(page, toQuery(filters));
  const selection = useSelection();
  const location = useLocation();
  const searching = Boolean(location.state?.search);
  const filtered = toQuery(filters) !== "";
  const { data } = candidates;
  const nobody = data?.total === 0 && !filtered;

  function show(next: Filters, nextPage = 0) {
    const changed = toAddress(next);
    if (nextPage > 0) changed.set("page", String(nextPage + 1));
    setAddress(changed);
  }

  return (
    <>
      <title>Candidates | Cherryproof</title>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold tracking-tight">Candidates</h1>
        {!nobody && <ButtonLink to="/resumes">Upload resumes</ButtonLink>}
      </div>
      {(filtered || (data && data.total > 0)) && (
        // The key puts the right words in the search field after "back" or "Clear filters".
        <FilterBar
          key={`${filters.text} ${searching ? location.key : ""}`}
          filters={filters}
          onChange={show}
          autoFocus={searching}
        />
      )}
      {candidates.isPending && <Loading what="candidates" rows={8} />}
      {candidates.isError && <LoadFailed error={candidates.error} onRetry={candidates.refetch} />}
      {nobody && (
        <EmptyPage
          title="Upload the first resumes"
          drawing={<PeopleDrawing />}
          action={<ButtonLink to="/resumes">Upload resumes</ButtonLink>}
        >
          Each one that can be read becomes a candidate.
        </EmptyPage>
      )}
      {data && filtered && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p role="status">
            {data.total === 0
              ? "No candidates fit these filters."
              : `${data.total} ${data.total === 1 ? "candidate fits" : "candidates fit"} these filters.`}
            {data.unknown_experience > 0 && (
              <span className="text-muted">
                {" "}
                {data.unknown_experience} more {data.unknown_experience === 1 ? "is" : "are"} left
                out because no job dates were found.
              </span>
            )}
          </p>
          <Button
            variant="outline"
            onClick={() => show({ text: "", skills: [], experience: "", job: "" })}
          >
            Clear filters
          </Button>
        </div>
      )}
      {data && data.items.length > 0 && (
        <div>
          <Checkbox
            className="mx-px px-5"
            checked={data.items.every((item) => selection.has(item.id))}
            onChange={() => selection.toggleAll(data.items.map((item) => item.id))}
          >
            Select everyone on this page
          </Checkbox>
          <ul className="sheet divide-line divide-y overflow-hidden">
            {data.items.map((candidate) => (
              <CandidateRow
                key={candidate.id}
                candidate={candidate}
                selected={selection.has(candidate.id)}
                onSelect={() => selection.toggle(candidate.id)}
              />
            ))}
          </ul>
        </div>
      )}
      {data && <Pages page={page} total={data.total} onChange={(next) => show(filters, next)} />}
      <SelectionBar selection={selection} jobId={filters.job} />
    </>
  );
}

interface CandidateRowProps {
  candidate: CandidateSummary;
  selected: boolean;
  onSelect: () => void;
}

function CandidateRow({ candidate, selected, onSelect }: CandidateRowProps) {
  const role = [candidate.latest_title, candidate.latest_company].filter(Boolean).join(", ");
  const more = candidate.skills.length - SHOWN_SKILLS;
  const name = candidate.full_name ?? "Name not found";
  return (
    <li className="hover:bg-panel relative flex items-center gap-3 px-5 py-3.5 transition-colors">
      <Checkbox
        className="relative z-10 max-lg:self-start"
        aria-label={`Select ${name}`}
        checked={selected}
        onChange={onSelect}
      />
      <div className="grid min-w-0 flex-1 gap-x-6 gap-y-2 lg:grid-cols-[3fr_3fr_12.5rem] lg:items-center">
        <div className="flex min-w-0 items-center gap-3">
          <Avatar name={candidate.full_name} />
          <div className="min-w-0">
            <Link
              to={`/candidates/${candidate.id}`}
              className="font-semibold wrap-anywhere after:absolute after:inset-0"
            >
              {name}
            </Link>
            <p className="text-muted wrap-anywhere">{role || "No job found"}</p>
          </div>
        </div>
        <p className="text-muted">
          {candidate.skills.slice(0, SHOWN_SKILLS).join(", ") || "No skills found"}
          {more > 0 && ` and ${more} more`}
        </p>
        <p className="lg:text-right">{formatExperience(candidate)}</p>
      </div>
      <ChevronRight aria-hidden className="text-muted size-4.5 shrink-0" />
    </li>
  );
}
