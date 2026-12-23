import type { ReactNode } from "react";

const tones = {
  green: "bg-[#dcf3e4] text-[#14603a]",
  amber: "bg-[#fdf0cd] text-[#744e00]",
  blue: "bg-chosen text-action-hover",
  grey: "bg-raised text-[#454a54]",
};

/** A short state in a coloured box. The word always says it too, so colour is never needed. */
export function Tag({ tone, children }: { tone: keyof typeof tones; children: ReactNode }) {
  return (
    <span className={`inline-block rounded-md px-2 py-0.5 text-sm font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
