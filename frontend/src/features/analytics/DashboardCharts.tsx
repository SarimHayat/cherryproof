import type { Overview } from "./api";
import { ApplicantsPerJob, ApplicationTrend } from "./charts";

/** Loaded separately, because the chart library is large and most pages do not need it. */
export default function DashboardCharts({ data }: { data: Overview }) {
  return (
    <div className="grid items-start gap-6 md:grid-cols-2">
      <ApplicationTrend data={data} />
      <ApplicantsPerJob data={data} />
    </div>
  );
}
