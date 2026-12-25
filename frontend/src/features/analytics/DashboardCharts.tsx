import type { MatchingOverview, Overview } from "./api";
import { ApplicantsPerJob, ApplicationTrend, scorePoints } from "./charts";
import { Columns } from "./Columns";

// Loaded separately, because the chart library is large and most pages do not need it.

export function Applications({ data }: { data: Overview }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 compact:gap-3">
      <ApplicationTrend data={data} />
      <ApplicantsPerJob data={data} />
    </div>
  );
}

export function ScoreColumns({ data }: { data: MatchingOverview }) {
  return <Columns title="How many people have each score" points={scorePoints(data)} />;
}
