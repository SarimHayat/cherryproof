import type { ReactNode } from "react";
import { Logo } from "./Logo";

/** One short message in the middle of the screen, for when there is no menu around it. */
export function FullPage({ children }: { children: ReactNode }) {
  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <div className="sheet w-full max-w-md p-7 sm:p-9">
        <Logo />
        <div className="mt-8 space-y-4">{children}</div>
      </div>
    </main>
  );
}
