import { type ReactNode, useEffect, useRef } from "react";

interface DropdownProps {
  open: boolean;
  onChange: (open: boolean) => void;
  label: string;
  /** The classes of the button. */
  look: string;
  /** The width of what opens. */
  width?: string;
  button: ReactNode;
  children: ReactNode;
}

/** Opens under its button. Escape, a click elsewhere, or leaving it with Tab closes it. */
export function Dropdown({
  open,
  onChange,
  label,
  look,
  width = "w-68",
  button,
  children,
}: DropdownProps) {
  const box = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const start = opener.current;
    const elsewhere = (event: Event) => {
      if (!box.current?.contains(event.target as Node)) onChange(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      onChange(false);
      start?.focus();
    };
    document.addEventListener("pointerdown", elsewhere);
    document.addEventListener("focusin", elsewhere);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", elsewhere);
      document.removeEventListener("focusin", elsewhere);
      document.removeEventListener("keydown", escape);
      // A choice that closes the menu takes the focus away with it. Give it back to the button.
      if (document.activeElement === document.body) start?.focus();
    };
  }, [open, onChange]);
  return (
    <div ref={box} className="relative">
      <button
        ref={opener}
        type="button"
        aria-label={label}
        aria-expanded={open}
        onClick={() => onChange(!open)}
        className={look}
      >
        {button}
      </button>
      {open && (
        <div
          className={`settle overlay shadow-lifted absolute top-full right-0 z-30 mt-2 space-y-3 rounded-2xl p-3 ${width}`}
        >
          {children}
        </div>
      )}
    </div>
  );
}
