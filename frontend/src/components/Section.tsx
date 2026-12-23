import type { ReactNode } from "react";

interface SectionProps {
  title: string;
  empty?: string | false;
  children: ReactNode;
}

export function Section({ title, empty, children }: SectionProps) {
  return (
    <section>
      <h2 className="border-line mb-4 border-b pb-2 text-xl font-semibold">{title}</h2>
      {empty ? <p className="text-muted">{empty}</p> : children}
    </section>
  );
}
