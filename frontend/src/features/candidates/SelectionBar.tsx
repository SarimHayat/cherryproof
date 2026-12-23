import { useState } from "react";
import { useNavigate } from "react-router";
import { Button } from "@/components/Button";
import { AddToJob } from "@/features/applications/AddToJob";
import type { Selection } from "./selection";

export const MAX_COMPARED = 4;

export function compareAddress(ids: string[], jobId = "") {
  const address = new URLSearchParams();
  if (jobId) address.set("job", jobId);
  for (const id of ids) address.append("candidate", id);
  return `/compare?${address}`;
}

/** What can be done with the chosen candidates. */
export function SelectionBar({ selection, jobId }: { selection: Selection; jobId?: string }) {
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState("");
  const navigate = useNavigate();
  const count = selection.ids.length;
  return (
    <>
      <p
        role="status"
        className={
          message && count === 0
            ? "bg-raised border-line text-candidate sticky bottom-4 z-20 rounded-2xl border p-4 font-medium shadow-lg shadow-black/40"
            : "sr-only"
        }
      >
        {count === 0 && message}
      </p>
      {count > 0 && (
        <section
          aria-label="Chosen candidates"
          className="bg-raised border-line sticky bottom-4 z-20 order-last flex flex-wrap items-center gap-3 rounded-2xl border p-3 pl-5 shadow-lg shadow-black/40"
        >
          <p className="mr-auto">
            <span className="font-semibold">{count} selected.</span>{" "}
            <span className="text-muted">
              {count === 1 && "Select another one to compare."}
              {count > MAX_COMPARED && `You can compare up to ${MAX_COMPARED}.`}
            </span>
          </p>
          <Button variant="quiet" onClick={selection.clear}>
            Clear
          </Button>
          <Button variant="outline" onClick={() => setAdding(true)}>
            Add to a job
          </Button>
          <Button
            disabled={count < 2 || count > MAX_COMPARED}
            onClick={() => navigate(compareAddress(selection.ids, jobId))}
          >
            Compare
          </Button>
        </section>
      )}
      {adding && (
        <AddToJob
          candidateIds={selection.ids}
          onClose={() => setAdding(false)}
          onDone={(result) => {
            setAdding(false);
            setMessage(result);
            selection.clear();
          }}
        />
      )}
    </>
  );
}
