import { LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

/** Sends the form. One whole piece, where the fields are in two. */
export function PieceButton({ busy, children }: { busy: boolean; children: ReactNode }) {
  return (
    <button
      type="submit"
      disabled={busy}
      aria-busy={busy || undefined}
      className="piece-button text-lg font-bold sm:text-xl"
    >
      {busy && <LoaderCircle aria-hidden className="size-5 motion-safe:animate-spin" />}
      {children}
    </button>
  );
}
