import { Tag } from "@/components/Tag";
import { type JobStatus, STATUS_LABELS } from "./api";

const tones = { draft: "amber", open: "blue", closed: "grey" } as const;

export function StatusLabel({ status }: { status: JobStatus }) {
  return <Tag tone={tones[status]}>{STATUS_LABELS[status]}</Tag>;
}
