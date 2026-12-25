import type { ReactNode } from "react";

interface SectionProps {
  title: string;
  empty?: string | false;
  /** Puts a card around it. */
  card?: boolean;
  children: ReactNode;
}

export function Section({ title, empty, card = false, children }: SectionProps) {
  return (
    <section className={card ? "sheet min-w-0 p-5 sm:p-6 compact:px-4.5 compact:py-4" : undefined}>
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {empty ? <p className="text-muted">{empty}</p> : children}
    </section>
  );
}
