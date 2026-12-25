import { useEffect, useRef, useState } from "react";
import { Avatar } from "@/components/Avatar";
import type { MatchSummary } from "./api";
import { nameOf, percent } from "./format";

const STEP = 30; // pixels between two people above each other
const MOST_LEVELS = 6;

/** Finds a free level for everyone, so that people with nearly the same score are stacked. */
export function levelsFor(scores: number[], near: number): number[] {
  const taken: number[][] = [];
  return scores.map((score) => {
    const room = (level: number[]) => Math.min(...level.map((other) => Math.abs(other - score)));
    let level = taken.findIndex((others) => room(others) > near);
    if (level < 0 && taken.length < MOST_LEVELS) level = taken.length;
    // When every level is full, take the one where they cover the least of somebody else.
    if (level < 0)
      level = taken.reduce((best, others, n) => (room(others) > room(taken[best]!) ? n : best), 0);
    (taken[level] ??= []).push(score);
    return level;
  });
}

interface StandingProps {
  items: MatchSummary[];
  /** How many people the whole list has. This page may show only some of them. */
  total: number;
  shown?: string;
  /** Whose name is written next to them. Without it, the chosen person's. */
  named?: string;
  onOpen: (person: string) => void;
}

/**
 * Where everyone on this page stands between 0 and 100%. It shows at a glance whether somebody is
 * far ahead or many are close together. The table below says the same in words, so this picture is
 * an extra for people who can see it and use a mouse.
 */
export function Standing({ items, total, shown, named = shown, onOpen }: StandingProps) {
  const line = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width || 640));
    if (line.current) observer.observe(line.current);
    return () => observer.disconnect();
  }, []);
  // A person's circle is 28 pixels wide, with a small gap around it.
  const levels = levelsFor(
    items.map((match) => match.score),
    32 / width,
  );
  /** The side of a person where their name covers nobody, if there is one. */
  const sideForName = (index: number) => {
    const { score } = items[index]!;
    const needed = nameOf(items[index]!).length * 8 + 34; // the letters, and the space around them
    const distances = items
      .filter((_, other) => other !== index && levels[other] === levels[index])
      .map((other) => (other.score - score) * width);
    if ((1 - score) * width > needed && distances.every((d) => d < 0 || d > needed)) {
      return "left-full ml-2.5";
    }
    if (score * width > needed && distances.every((d) => d > 0 || d < -needed)) {
      return "right-full mr-2.5";
    }
    return null;
  };
  const height = (Math.max(...levels) + 1) * STEP;
  const chosen = items.find((match) => match.id === shown);
  return (
    <div aria-hidden className="px-5 pt-4 pb-3 max-sm:hidden compact:py-0">
      <p className="text-muted text-sm compact:hidden">
        {total > items.length
          ? `Where these ${items.length} people stand`
          : "Where everyone stands"}
      </p>
      <div ref={line} className="relative mx-3.5" style={{ height: height + 14 }}>
        {chosen && (
          <span
            className="absolute bottom-0 w-px -translate-x-1/2 bg-action transition-[left] duration-300 motion-reduce:transition-none"
            style={{ left: percent(chosen.score), height: 6 }}
          />
        )}
        {items.map((match, index) => {
          const open = match.id === shown;
          return (
            <button
              key={match.candidate_id}
              type="button"
              tabIndex={-1}
              // The keyboard uses the table, so a click must not move the focus here.
              onMouseDown={(event) => event.preventDefault()}
              title={`${nameOf(match)}, ${percent(match.score)}`}
              onClick={() => onOpen(match.id)}
              className={`absolute -translate-x-1/2 rounded-full transition-[transform,box-shadow] duration-200 hover:z-20 hover:-translate-y-0.5 ${
                open ? "z-10 ring-2 ring-action ring-offset-2 ring-offset-canvas" : "ring-2 ring-canvas"
              }`}
              style={{ left: percent(match.score), bottom: 8 + levels[index]! * STEP }}
            >
              <Avatar name={match.candidate_name} size="small" tone={match.decision} />
              {match.id === named && sideForName(index) && (
                <span
                  className={`absolute top-1/2 -translate-y-1/2 text-sm font-semibold whitespace-nowrap ${sideForName(index)}`}
                >
                  {nameOf(match)}
                </span>
              )}
            </button>
          );
        })}
      </div>
      <div className="border-control/60 text-muted relative mx-3.5 h-6 border-t text-xs tabular-nums">
        {[0, 25, 50, 75, 100].map((mark) => (
          <span
            key={mark}
            className="before:bg-control/60 absolute top-1.5 -translate-x-1/2 before:absolute before:-top-1.5 before:left-1/2 before:h-1 before:w-px"
            style={{ left: `${mark}%` }}
          >
            {mark}%
          </span>
        ))}
      </div>
    </div>
  );
}
