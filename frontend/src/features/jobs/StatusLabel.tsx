import { type JobStatus, STATUS_LABELS } from "./api";

const looks: Record<JobStatus, string> = {
  draft: "text-warning",
  open: "text-job",
  closed: "text-muted",
};

export function StatusLabel({ status }: { status: JobStatus }) {
  return <span className={`font-medium ${looks[status]}`}>{STATUS_LABELS[status]}</span>;
}
