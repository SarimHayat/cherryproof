import type { ReactNode } from "react";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { Dialog } from "./Dialog";

interface ConfirmDialogProps {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  busy: boolean;
  error?: string;
  onConfirm: () => void;
  onClose: () => void;
  /** Something milder that may be enough. */
  instead?: { label: string; onClick: () => void };
}

/** Asks before something that cannot be undone. Render it only while it should be open. */
export function ConfirmDialog(props: ConfirmDialogProps) {
  const { title, children, confirmLabel, busy, error, onConfirm, onClose, instead } = props;
  return (
    <Dialog title={title} busy={busy} onClose={onClose}>
      <div className="text-muted mt-2 space-y-4">
        {children}
        {error && <Alert>{error}</Alert>}
      </div>
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="quiet" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        {instead && (
          <Button variant="outline" onClick={instead.onClick} disabled={busy}>
            {instead.label}
          </Button>
        )}
        <Button variant="danger" onClick={onConfirm} busy={busy}>
          {confirmLabel}
        </Button>
      </div>
    </Dialog>
  );
}
