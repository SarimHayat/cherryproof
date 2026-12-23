import { type ReactNode, useEffect, useId, useRef } from "react";
import { Alert } from "./Alert";
import { Button } from "./Button";

interface ConfirmDialogProps {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  busy: boolean;
  error?: string;
  onConfirm: () => void;
  onClose: () => void;
}

/** Asks before something that cannot be undone. Render it only while it should be open. */
export function ConfirmDialog(props: ConfirmDialogProps) {
  const { title, children, confirmLabel, busy, error, onConfirm, onClose } = props;
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      className="bg-panel border-line text-ink m-auto w-[min(28rem,calc(100vw-2rem))] rounded-2xl border p-6 backdrop:bg-black/60"
    >
      <h2 id={titleId} className="text-xl font-semibold wrap-anywhere">
        {title}
      </h2>
      <div className="text-muted mt-2 space-y-4">
        {children}
        {error && <Alert>{error}</Alert>}
      </div>
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="quiet" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button variant="danger" onClick={onConfirm} busy={busy}>
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  );
}
