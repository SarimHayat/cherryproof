import type { ReactNode } from "react";
import { CherryShape, FRUIT } from "./Cherry";

interface EmptyPageProps {
  title: string;
  /** What to do first, in one sentence. */
  children: ReactNode;
  drawing: ReactNode;
  /** The one button that leads there. */
  action: ReactNode;
}

/** A page with nothing on it yet: a drawing of what will be here, and how to begin. */
export function EmptyPage({ title, children, drawing, action }: EmptyPageProps) {
  return (
    <section className="sheet flex flex-col items-center px-6 py-10 text-center sm:py-14 compact:py-9">
      <svg aria-hidden viewBox="0 0 220 130" className="mb-5 h-36 max-w-full">
        {drawing}
      </svg>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-muted mt-1 mb-5 max-w-[46ch]">{children}</p>
      {action}
    </section>
  );
}

const EMPTY = "stroke-control fill-none";
const LINES = [44, 60, 52, 60, 34, 26];
const HEADS = [23, 19, 21, 14, 16];

/** A job description that has been read. */
export function JobDrawing() {
  return (
    <>
      <rect
        x="56"
        y="8"
        width="88"
        height="114"
        rx="10"
        strokeWidth={1.6}
        className="fill-tile stroke-control"
      />
      {LINES.map((width, line) => (
        <rect
          key={line}
          x="70"
          y={line === 0 ? 26 : 32 + 12 * line + (line > 2 ? 6 : 0)}
          width={width}
          height={line === 0 ? 8 : 5}
          rx="2.5"
          className={line === 0 ? "fill-control" : "fill-bar"}
        />
      ))}
      <g transform="translate(108 44) scale(0.32)">
        <CherryShape draw />
      </g>
    </>
  );
}

/** One person, and room for more. */
export function PeopleDrawing() {
  return (
    <>
      <g transform="translate(-4 18) scale(0.38)">
        <CherryShape draw />
      </g>
      {[66, 136].map((x) => (
        <path
          key={x}
          d={FRUIT}
          transform={`translate(${x} 18) scale(0.38)`}
          strokeWidth={4.2}
          strokeDasharray="13 13"
          strokeLinecap="round"
          className={EMPTY}
        />
      ))}
    </>
  );
}

/** The five columns of the hiring board, with one person in the first. */
export function BoardDrawing() {
  return (
    <>
      {HEADS.map((width, column) => (
        <g key={column} transform={`translate(${7 + 42 * column} 10)`}>
          <rect width="37" height="110" rx="9" className="fill-raised" />
          <rect x="7" y="8" width={width} height="4" rx="2" className="fill-control" />
          {column > 0 && (
            <rect
              x="6.5"
              y="22"
              width="24"
              height="30"
              rx="5"
              strokeWidth={1.3}
              strokeDasharray="3 4"
              strokeLinecap="round"
              className={EMPTY}
            />
          )}
        </g>
      ))}
      <g transform="translate(6.5 28) scale(0.155)">
        <CherryShape draw />
      </g>
    </>
  );
}
