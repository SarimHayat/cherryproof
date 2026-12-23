import type { ReactNode } from "react";

const tones = {
  green: "bg-[#bfe0cd] text-[#07432f]",
  amber: "bg-[#fdecc4] text-[#6b4700]",
  blue: "bg-[#bfe0cd] text-[#07432f]",
  grey: "bg-raised text-[#454a54]",
};

/** A short state in a coloured box. The word always says it too, so colour is never needed. */
export function Tag({ tone, children }: { tone: keyof typeof tones; children: ReactNode }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
