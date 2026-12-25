import { type ReactNode, useId, useState } from "react";
import { Link } from "react-router";
import { Button } from "@/components/Button";
import { BarRows } from "./BarRows";
import { Columns } from "./Columns";

export interface Point {
  label: string;
  value: number;
  /** What the value means in words, for the tooltip and the table. */
  text: string;
  /** Columns only: drawn in green. When no point says so, the highest one is green. */
  bright?: boolean;
  /** Where to see the entries behind this number. */
  to?: string;
}

interface ChartCardProps {
  title: string;
  note?: ReactNode;
  points: Point[];
  /** Rows suit names and categories. Columns suit time and ranges, which have an order. */
  shape: "rows" | "columns";
  /** The value a full bar stands for. Without it, the longest bar fills the space. */
  full?: number;
  /** Table headings: what is counted, and what the numbers are. */
  headings: [string, string];
  empty: ReactNode;
}

/** One chart with its title, an explanation, and the same numbers as a table. */
export function ChartCard({ title, note, points, shape, full, headings, empty }: ChartCardProps) {
  const [asTable, setAsTable] = useState(false);
  const titleId = useId();
  const hasData = points.some((point) => point.value > 0) || (full && points.length > 0);
  return (
    <section
      aria-labelledby={titleId}
      className="sheet flex h-full min-w-0 flex-col p-5 sm:p-6 compact:px-4.5 compact:py-4"
    >
      <div className="flex items-start justify-between gap-4">
        <h3 id={titleId} className="pt-1.5 text-base font-semibold">
          {title}
        </h3>
        {hasData && (
          <Button
            variant="quiet"
            className="-mr-2 shrink-0 text-sm"
            onClick={() => setAsTable(!asTable)}
            aria-label={`${asTable ? "Chart" : "Table"}: ${title}`}
          >
            {asTable ? "Chart" : "Table"}
          </Button>
        )}
      </div>
      {!hasData && <div className="text-muted mt-2">{empty}</div>}
      {hasData && note && <p className="text-muted mt-1 text-sm">{note}</p>}
      {hasData && (
        <div className="mt-5">
          {asTable ? (
            <DataTable title={title} points={points} headings={headings} />
          ) : shape === "rows" ? (
            <BarRows title={title} points={points} full={full} />
          ) : (
            <Columns title={title} points={points} />
          )}
        </div>
      )}
    </section>
  );
}

type DataTableProps = Pick<ChartCardProps, "title" | "points" | "headings">;

function DataTable({ title, points, headings }: DataTableProps) {
  return (
    <table className="w-full">
      <caption className="sr-only">{title}</caption>
      <thead className="text-muted text-left text-sm">
        <tr>
          <th scope="col" className="pb-2 font-normal">
            {headings[0]}
          </th>
          <th scope="col" className="pb-2 text-right font-normal">
            {headings[1]}
          </th>
        </tr>
      </thead>
      <tbody>
        {points.map((point, index) => (
          <tr key={index} className="border-line border-t">
            <th scope="row" className="py-2 pr-4 text-left font-normal wrap-anywhere">
              {point.to ? (
                <Link to={point.to} className="underline">
                  {point.label}
                </Link>
              ) : (
                point.label
              )}
            </th>
            <td className="py-2 text-right tabular-nums">{point.text}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
