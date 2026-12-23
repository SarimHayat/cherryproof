import type { ReactNode } from "react";

interface SectionProps {
  title: string;
  empty?: string | false;
  children: ReactNode;
}

export function Section({ title, empty, children }: SectionProps) {
  return (
    <section>
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {empty ? <p className="text-muted">{empty}</p> : children}
    </section>
  );
}
