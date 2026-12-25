import { NavLink } from "react-router";

const VIEWS = [
  ["", "Job"],
  ["/matches", "Ranking"],
  ["/hiring", "Hiring"],
] as const;

/** The three sides of a job: what it asks for, choosing people, and what happens with them. */
export function JobViews({ jobId }: { jobId: string }) {
  return (
    <nav aria-label="This job" className="rimmed bg-panel flex gap-1 rounded-full p-1">
      {VIEWS.map(([to, label]) => (
        <NavLink
          key={to}
          end
          to={`/jobs/${jobId}${to}`}
          className="hover:bg-raised aria-[current=page]:picked tap inline-flex items-center rounded-full px-4 font-medium transition-colors"
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
