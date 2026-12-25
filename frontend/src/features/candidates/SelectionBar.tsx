import { type ReactNode, useRef, useState } from "react";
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

interface SelectionBarProps {
  selection: Selection;
  jobId?: string;
  /** Buttons in place of "Add to a job". They pass on what they did, in words. */
  actions?: (done: (result: string) => void) => ReactNode;
}

/** What can be done with the chosen candidates. */
export function SelectionBar({ selection, jobId, actions }: SelectionBarProps) {
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState("");
  const status = useRef<HTMLParagraphElement>(null);
  const navigate = useNavigate();
  const count = selection.ids.length;

  function done(result: string) {
    setMessage(result);
    selection.clear();
    // The bar with the button goes away, so the keyboard goes on from the message.
    status.current?.focus();
  }

  return (
    <>
      <p
        ref={status}
        tabIndex={-1}
        role="status"
        className={
          message && count === 0
            ? "bg-canvas text-found shadow-lifted sticky bottom-4 z-20 rounded-xl p-4 font-medium outline-none"
            : "sr-only"
        }
      >
        {count === 0 && message}
      </p>
      {count > 0 && (
        <section
          aria-label="Chosen candidates"
          className="settle bg-canvas shadow-lifted sticky bottom-4 z-20 order-last flex flex-wrap items-center gap-3 rounded-xl p-3 pl-5"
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
          {actions ? (
            actions(done)
          ) : (
            <Button variant="outline" onClick={() => setAdding(true)}>
              Add to a job
            </Button>
          )}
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
            done(result);
          }}
        />
      )}
    </>
  );
}
