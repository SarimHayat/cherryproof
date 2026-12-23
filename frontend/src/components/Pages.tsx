import { PAGE_SIZE } from "@/api/client";
import { Button } from "./Button";

interface PagesProps {
  page: number;
  total: number;
  onChange: (page: number) => void;
}

/** Previous and next links for a long list. Shows nothing when everything fits on one page. */
export function Pages({ page, total, onChange }: PagesProps) {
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
