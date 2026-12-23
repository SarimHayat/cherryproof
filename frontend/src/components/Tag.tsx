import type { ReactNode } from "react";

const tones = {
  green: "bg-good text-good-ink",
  amber: "bg-caution text-caution-ink",
  blue: "bg-good text-good-ink",
  grey: "bg-raised text-muted",
};

/** A short state in a coloured box. The word always says it too, so colour is never needed. */
export function Tag({ tone, children }: { tone: keyof typeof tones; children: ReactNode }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
