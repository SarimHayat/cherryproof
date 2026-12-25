import { CalendarDays, ListChecks, Star, Users } from "lucide-react";
import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { CheckingContext } from "@/components/checking";
import { ButtonLink } from "@/components/ButtonLink";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EvidenceNote } from "@/components/EvidenceNote";
import { Lines } from "@/components/Lines";
import { Section } from "@/components/Section";
import { StatTile, StatTiles } from "@/components/StatTile";
import { useBoard } from "@/features/hiring/api";
import {
  type Job,
  type JobStatus,
  type Requirement,
  useAnalyzeJob,
  useConfirmRequirement,
  useDeleteJob,
  useEditJob,
} from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";
import { JobViews } from "@/features/jobs/JobViews";
import { StatusLabel } from "@/features/jobs/StatusLabel";

export function JobPage() {
  return <JobLoader>{(job) => <JobView job={job} />}</JobLoader>;
}

const NEXT_STATUS: Record<JobStatus, { status: JobStatus; label: string }> = {
  draft: { status: "open", label: "Open for matching" },
  open: { status: "closed", label: "Close job" },
  closed: { status: "open", label: "Reopen job" },
};

function JobView({ job }: { job: Job }) {
  const saved = Boolean(useLocation().state?.saved);
  const edit = useEditJob(job.id);
  const confirm = useConfirmRequirement(job.id);
  const next = NEXT_STATUS[job.status];
  const of = (kind: Requirement["kind"], importance?: Requirement["importance"]) =>
    job.requirements.filter(
      (item) => item.kind === kind && (!importance || item.importance === importance),
    );
  const years = Math.max(0, ...of("experience").map((item) => item.minimum_years ?? 0));
  return (
    <CheckingContext
      value={{ source: "job description", editTo: `/jobs/${job.id}/requirements`, confirm }}
    >
      <title>{`${job.title} | Cherryproof`}</title>
      {saved && (
        <p role="status" className="text-found font-medium">
          Changes saved
        </p>
      )}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
            <h1 className="min-w-0 text-2xl font-semibold tracking-tight wrap-anywhere">
              {job.title}
            </h1>
            <JobViews jobId={job.id} />
          </div>
          <p className="mt-1.5 flex flex-wrap items-center gap-3">
            <StatusLabel status={job.status} />
            {job.applicants === 0 ? (
              <span className="text-muted">No applicants yet</span>
            ) : (
              <Link to={`/candidates?job=${job.id}`} className="text-action underline">
                {job.applicants} {job.applicants === 1 ? "applicant" : "applicants"}
              </Link>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {job.status !== "draft" && <ButtonLink to="matches">Open the ranking</ButtonLink>}
          <Button
            variant={job.status === "draft" ? "primary" : "outline"}
            busy={edit.isPending}
            onClick={() => edit.mutate({ status: next.status })}
          >
            {next.label}
          </Button>
          <ButtonLink to="edit" variant="outline">
            Edit description
          </ButtonLink>
          <DeleteJob job={job} />
        </div>
      </div>
      {edit.isError && <Alert>{edit.error.message}</Alert>}
      {job.status === "draft" && !job.requirements_outdated && (
        <p className="sheet p-4">
          Check the requirements against the description and correct any mistakes. Then open the job
          for matching, to compare candidates with it.
        </p>
      )}
      {job.requirements_outdated && <Outdated id={job.id} />}
      {job.left_out.length > 0 && (
        <div className="notice p-4">
          <p className="text-warning">
            Left out, because Cherryproof does not use personal characteristics such as age, gender
            or nationality:
          </p>
          <ul className="mt-2 space-y-1">
            {job.left_out.map((text, index) => (
              <li key={index} className="wrap-anywhere">
                {text}
              </li>
            ))}
          </ul>
        </div>
      )}
      <StatTiles>
        <StatTile
          icon={ListChecks}
          value={of("skill", "required").length}
          label="Required skills"
        />
        <StatTile icon={Star} value={of("skill", "preferred").length} label="Preferred skills" />
        <StatTile
          icon={CalendarDays}
          value={years > 0 ? `${years} ${years === 1 ? "year" : "years"}` : "None"}
          label="Experience asked for"
        />
        <StatTile icon={Users} value={job.applicants} label="People who applied" />
      </StatTiles>
      <div className="grid items-start gap-4 lg:grid-cols-[5fr_4fr] compact:gap-3">
        <div className="sheet min-w-0 space-y-7 p-5 sm:p-7 compact:px-4.5 compact:py-4">
          <div className="-mt-1 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">What this job asks for</h2>
            <ButtonLink to="requirements" variant="outline">
              Edit requirements
            </ButtonLink>
          </div>
          <Group title="Required skills" items={of("skill", "required")} />
          <Group title="Preferred skills" items={of("skill", "preferred")} />
          <Group title="Experience" items={of("experience")} showImportance />
          <Group title="Education" items={of("education")} showImportance />
          <Group title="Technical and other requirements" items={of("technical")} showImportance />
          <Group title="Responsibilities" items={of("responsibility")} />
        </div>
        <div className="sheet min-w-0 p-5 sm:p-7 compact:px-4.5 compact:py-4">
          <Section title="Job description">
            <Lines text={job.description} className="text-muted" />
          </Section>
        </div>
      </div>
    </CheckingContext>
  );
}

interface GroupProps {
  title: string;
  items: Requirement[];
  showImportance?: boolean;
}

function Group({ title, items, showImportance = false }: GroupProps) {
  return (
    <section>
      <h3 className="mb-2 font-semibold">{title}</h3>
      {items.length === 0 && <p className="text-muted">None found.</p>}
      <ul className="space-y-3">
        {items.map((item) => (
          <li key={item.id}>
            <p className="wrap-anywhere">{item.text}</p>
            {item.kind === "experience" && (
              <p className="text-muted text-sm">
                {[
                  item.minimum_years != null &&
                    `At least ${item.minimum_years} ${item.minimum_years === 1 ? "year" : "years"}`,
                  item.skills.length > 0 && `with ${item.skills.join(" or ")}`,
                ]
                  .filter(Boolean)
                  .join(" ")}
              </p>
            )}
            {showImportance && item.importance === "preferred" && (
              <p className="text-muted text-sm">Preferred</p>
            )}
            <EvidenceNote evidence={item} value={item.text} entry={item.id} what={item.text} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function Outdated({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  const analyze = useAnalyzeJob(id);
  return (
    <div className="notice flex flex-wrap items-center justify-between gap-4 p-4">
      <p className="text-warning">
        The description has changed since these requirements were read from it.
      </p>
      <Button variant="outline" onClick={() => setOpen(true)}>
        Read requirements again
      </Button>
      {open && (
        <ConfirmDialog
          title="Read requirements again?"
          confirmLabel="Replace requirements"
          busy={analyze.isPending}
          error={analyze.error?.message}
          onConfirm={() => analyze.mutate(undefined, { onSuccess: () => setOpen(false) })}
          onClose={() => setOpen(false)}
        >
          <p>All current requirements are replaced, including the ones you edited.</p>
        </ConfirmDialog>
      )}
    </div>
  );
}

function DeleteJob({ job }: { job: Job }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Delete
      </Button>
      {open && <DeleteDialog job={job} onClose={() => setOpen(false)} />}
    </>
  );
}

function DeleteDialog({ job, onClose }: { job: Job; onClose: () => void }) {
  const remove = useDeleteJob(job.id);
  const close = useEditJob(job.id);
  const navigate = useNavigate();
  const people = useBoard(job.id).data?.people.length ?? 0;
  return (
    <ConfirmDialog
      title={`Delete ${job.title}?`}
      confirmLabel="Delete job"
      busy={remove.isPending || close.isPending}
      error={(remove.error ?? close.error)?.message}
      onConfirm={() => remove.mutate(undefined, { onSuccess: () => navigate("/jobs") })}
      onClose={onClose}
      instead={
        job.status === "open"
          ? {
              label: "Close it instead",
              onClick: () => close.mutate({ status: "closed" }, { onSuccess: onClose }),
            }
          : undefined
      }
    >
      <p>
        This deletes the job with its requirements, all scores for it and your decisions. The
        candidates themselves stay.
      </p>
      {people > 0 && (
        <p>
          Its hiring board goes too, with the stages, interview dates and notes of {people}{" "}
          {people === 1 ? "person" : "people"}.
        </p>
      )}
      <p>
        This cannot be undone.
        {job.status === "open" && " Closing the job stops the matching and keeps everything."}
      </p>
    </ConfirmDialog>
  );
}
