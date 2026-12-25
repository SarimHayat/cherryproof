import { X } from "lucide-react";
import { type ReactNode, useLayoutEffect, useRef } from "react";
import { Announcer } from "./Announcer";

interface SidePanelProps {
  label: string;
  children: ReactNode;
  onClose: () => void;
}

/** Slides over the right of the window, and fills a phone. Render it only while it is open. */
export function SidePanel({ label, children, onClose }: SidePanelProps) {
  const ref = useRef<HTMLDialogElement>(null);
  // Closed before it leaves the page, so that the browser gives the focus back.
  useLayoutEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={label}
      onCancel={(event) => {
        // A question on top of this panel closes on its own.
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        // The content fills the panel, so a click on the panel itself is a click beside it.
        if (event.target === event.currentTarget) onClose();
      }}
      className="slide-in bg-canvas text-ink backdrop:bg-backdrop my-0 mr-0 ml-auto h-dvh max-h-none w-[27rem] max-w-full overflow-y-auto overscroll-contain lg:my-5 lg:mr-5 lg:h-[calc(100dvh-2.5rem)] lg:rounded-r-[2rem]"
    >
      <div className="relative min-h-full p-5 sm:p-7">
        <button
          type="button"
          aria-label="Close"
          onClick={onClose}
          className="round-button bg-panel hover:bg-raised absolute top-5 right-5 sm:top-7 sm:right-7"
        >
          <X aria-hidden className="size-5" />
        </button>
        {children}
        <Announcer />
      </div>
    </dialog>
  );
}
