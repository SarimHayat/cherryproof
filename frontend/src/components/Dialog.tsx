import { type ReactNode, useEffect, useId, useRef } from "react";

interface DialogProps {
  title: string;
  children: ReactNode;
  /** While busy, Escape does not close the dialog. */
  busy?: boolean;
  onClose: () => void;
}

/** A window above the page. Render it only while it should be open. */
export function Dialog({ title, children, busy = false, onClose }: DialogProps) {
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
      {children}
    </dialog>
  );
}
