import { type FormEvent, useId, useState } from "react";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { Dialog } from "@/components/Dialog";
import type { Job } from "@/features/jobs/api";
import { type FileKind, useShareShortlist } from "./api";

const KINDS: { kind: FileKind; name: string; use: string }[] = [
  { kind: "pdf", name: "PDF", use: "Easy to read and print" },
  { kind: "excel", name: "Excel", use: "Sort and add comments" },
];

interface ShareDialogProps {
  job: Job;
  /** How many people the file will be about. */
  count: number;
  /** Whether others were not selected, and so are left out. */
  leavesOut: boolean;
  onClose: () => void;
}

/** Makes a file for the hiring manager. Private details only go in when they are ticked. */
export function ShareDialog({ job, count, leavesOut, onClose }: ShareDialogProps) {
  const [kind, setKind] = useState<FileKind>("pdf");
  const [contact, setContact] = useState(false);
  const [notes, setNotes] = useState(false);
  const share = useShareShortlist(job);
  const group = useId();

  function submit(event: FormEvent) {
    event.preventDefault();
    share.mutate({ kind, contact, notes }, { onSuccess: onClose });
  }
  return (
    <Dialog title="Share shortlist" busy={share.isPending} onClose={onClose}>
      <form onSubmit={submit}>
        <p className="text-muted mt-1">
          Make a file about {count === 1 ? "this person" : `these ${count} people`} for the hiring
          manager.{leavesOut && " People you did not select are left out."}
        </p>
        <fieldset className="mt-5 grid gap-3 sm:grid-cols-2">
          <legend className="sr-only">Kind of file</legend>
          {KINDS.map((choice) => (
            <label
              key={choice.kind}
              className="border-control has-checked:border-action has-checked:bg-chosen has-checked:outline-action has-focus-visible:outline-action cursor-pointer rounded-2xl border px-4 py-3 transition-colors has-checked:outline-1 has-focus-visible:outline-2 has-focus-visible:outline-offset-2"
            >
              <span className="flex items-center gap-2.5 font-semibold">
                <input
                  type="radio"
                  name={group}
                  checked={kind === choice.kind}
                  onChange={() => setKind(choice.kind)}
                  className="outline-none"
                />
                {choice.name}
              </span>
              <span className="text-muted mt-1 block text-sm">{choice.use}</span>
            </label>
          ))}
        </fieldset>
        <fieldset className="mt-5 flex flex-col items-start">
          <legend className="font-semibold">Also include</legend>
          <Checkbox checked={contact} onChange={(event) => setContact(event.target.checked)}>
            Email addresses and phone numbers
          </Checkbox>
          <Checkbox checked={notes} onChange={(event) => setNotes(event.target.checked)}>
            Your notes
          </Checkbox>
        </fieldset>
        {share.isError && (
          <div className="mt-4">
            <Alert>{share.error.message}</Alert>
          </div>
        )}
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose} disabled={share.isPending}>
            Cancel
          </Button>
          <Button type="submit" busy={share.isPending}>
            Download {KINDS.find((choice) => choice.kind === kind)?.name}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
