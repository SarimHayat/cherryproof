import { type ReactNode, useId, useLayoutEffect, useRef } from "react";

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
  // A layout effect closes it while it is still on the page. Only then does the browser give the
  // focus back to the button that opened it.
  useLayoutEffect(() => {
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
      className="settle bg-canvas text-ink shadow-lifted m-auto w-[min(28rem,calc(100vw-2rem))] rounded-2xl p-6 backdrop:bg-backdrop"
    >
      <h2 id={titleId} className="text-lg font-semibold tracking-tight wrap-anywhere">
        {title}
      </h2>
      {children}
    </dialog>
  );
}
