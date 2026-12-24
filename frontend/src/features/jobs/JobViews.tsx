import { NavLink } from "react-router";

/** The two sides of a job: choosing people, and what happens with those on the shortlist. */
export function JobViews({ jobId }: { jobId: string }) {
  return (
    <nav aria-label="This job" className="bg-panel flex gap-1 rounded-full p-1">
      {[
        ["matches", "Ranking"],
        ["hiring", "Hiring"],
      ].map(([to, label]) => (
        <NavLink
          key={to}
          to={`/jobs/${jobId}/${to}`}
          className="hover:bg-raised aria-[current=page]:bg-action aria-[current=page]:text-on-action tap inline-flex items-center rounded-full px-4 font-medium transition-colors"
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
