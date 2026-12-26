import type { MatchingOverview } from "./api";
import { scorePoints } from "./charts";
import { Columns } from "./Columns";

// Loaded separately, because the chart library is large and most pages do not need it.
export default function ScoreColumns({ data }: { data: MatchingOverview }) {
  return <Columns title="How many people have each score" points={scorePoints(data)} />;
}
