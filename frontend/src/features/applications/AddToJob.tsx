import { type FormEvent, useState } from "react";
import { ApiError } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Dialog } from "@/components/Dialog";
import { SelectField } from "@/components/SelectField";
import { TextField } from "@/components/TextField";
import { today } from "@/features/candidates/format";
import { useJobOptions } from "@/features/jobs/api";
import { JobOptions } from "@/features/jobs/JobOptions";
import { useAddApplicants } from "./api";

interface AddToJobProps {
  candidateIds: string[];
  onDone: (message: string) => void;
  onClose: () => void;
}

/** Asks which job the chosen candidates applied for, and when. */
export function AddToJob({ candidateIds, onDone, onClose }: AddToJobProps) {
  const jobs = useJobOptions();
  const add = useAddApplicants();
  const [jobId, setJobId] = useState("");
  const [appliedOn, setAppliedOn] = useState(today);
  const people = candidateIds.length === 1 ? "candidate" : `${candidateIds.length} candidates`;

  function save(event: FormEvent) {
    event.preventDefault();
    add.mutate(
      { jobId, candidate_ids: candidateIds, applied_on: appliedOn },
      {
        onSuccess: ({ added, already_there: already }) => {
          const title = jobs.data?.items.find((job) => job.id === jobId)?.title;
          onDone(
            [
              added > 0 && `Added ${added} to ${title}.`,
              already > 0 && `${already} had already applied.`,
            ]
              .filter(Boolean)
              .join(" "),
          );
        },
      },
    );
  }

  return (
    <Dialog title={`Add ${people} to a job`} busy={add.isPending} onClose={onClose}>
      {jobs.data?.total === 0 ? (
        <div className="mt-3 space-y-6">
          <p className="text-muted">You have no jobs yet. Add one first.</p>
          <div className="flex flex-wrap justify-end gap-3">
            <Button variant="quiet" onClick={onClose}>
              Cancel
            </Button>
            <ButtonLink to="/jobs/new">Add a job</ButtonLink>
          </div>
        </div>
      ) : (
        <form onSubmit={save} className="mt-4 space-y-5">
          <SelectField
            label="Job they applied for"
            required
            value={jobId}
            onChange={(event) => setJobId(event.target.value)}
          >
            <option value="">Choose a job</option>
            <JobOptions />
          </SelectField>
          <TextField
            label="Date they applied"
            type="date"
            required
            min="2000-01-01"
            max={today()}
            value={appliedOn}
            onChange={(event) => setAppliedOn(event.target.value)}
            error={add.error instanceof ApiError ? add.error.fields.applied_on : undefined}
          />
          {jobs.isError && <Alert>{jobs.error.message}</Alert>}
          {add.isError && <Alert>{add.error.message}</Alert>}
          <div className="flex flex-wrap justify-end gap-3">
            <Button variant="quiet" onClick={onClose} disabled={add.isPending}>
              Cancel
            </Button>
            <Button type="submit" busy={add.isPending}>
              Add to job
            </Button>
          </div>
        </form>
      )}
    </Dialog>
  );
}
