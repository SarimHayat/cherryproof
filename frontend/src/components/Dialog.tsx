import { X } from "lucide-react";
import { type ReactNode, useId, useLayoutEffect, useRef } from "react";

interface DialogProps {
  title: string;
  children: ReactNode;
  /** While busy, Escape does not close the dialog. */
  busy?: boolean;
  /** More room, and a cross to close it. For a window with several ways to go on. */
  wide?: boolean;
  onClose: () => void;
}

/** A window above the page. Render it only while it should be open. */
export function Dialog({ title, children, busy = false, wide = false, onClose }: DialogProps) {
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
      className={`settle bg-canvas text-ink shadow-lifted m-auto rounded-2xl p-6 backdrop:bg-backdrop ${wide ? "w-[min(37rem,calc(100vw-1.5rem))] max-sm:p-5" : "w-[min(28rem,calc(100vw-2rem))]"}`}
    >
      <div className="flex items-start justify-between gap-3">
        <h2
          id={titleId}
          className={`min-w-0 font-semibold tracking-tight wrap-anywhere ${wide ? "mt-1.5 text-xl leading-tight" : "text-lg"}`}
        >
          {title}
        </h2>
        {wide && (
          <button
            type="button"
            aria-label="Close"
            disabled={busy}
            onClick={onClose}
            className="round-button bg-panel hover:bg-raised"
          >
            <X aria-hidden className="size-5" />
          </button>
        )}
      </div>
      {children}
    </dialog>
  );
}
