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
      className="bg-canvas border-line text-ink m-auto w-[min(28rem,calc(100vw-2rem))] rounded-lg border p-6 shadow-xl backdrop:bg-black/35"
    >
      <h2 id={titleId} className="text-lg font-semibold wrap-anywhere">
        {title}
      </h2>
      {children}
    </dialog>
  );
}
