import { STATUS_LABELS, useJobOptions } from "./api";

/** The choices inside a job select. A selected job that is not in the list keeps its place. */
export function JobOptions({ selected = "" }: { selected?: string }) {
  const jobs = useJobOptions();
  const items = jobs.data?.items ?? [];
  return (
    <>
      {selected && !items.some((job) => job.id === selected) && (
        <option value={selected}>{jobs.isPending ? "Loading" : "Another job"}</option>
      )}
      {items.map((job) => (
        <option key={job.id} value={job.id}>
          {job.title}
          {job.status !== "open" && ` (${STATUS_LABELS[job.status].toLowerCase()})`}
        </option>
      ))}
    </>
  );
}
