import { type RectangleProps, Rectangle } from "recharts";

const STRIPES = [
  ["bright", "var(--color-stripe)"],
  ["pale", "var(--color-stripe-pale)"],
] as const;

/** The slanted stripes for the bars of one chart. The id must be different for each chart. */
export function HatchDefs({ id }: { id: string }) {
  return (
    <defs>
      {STRIPES.map(([name, colour]) => (
        <pattern
          key={name}
          id={`${id}-${name}`}
          width="9"
          height="9"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(-20)"
        >
          <rect width="9" height="4" fill={colour} />
        </pattern>
      ))}
    </defs>
  );
}

type HatchedBarProps = Pick<RectangleProps, "x" | "y" | "width" | "height" | "radius"> & {
  id: string;
  /** Green. The others are grey. */
  bright: boolean;
};

export function HatchedBar({ id, bright, ...box }: HatchedBarProps) {
  return (
    <>
      <Rectangle
        {...box}
        fill={bright ? "var(--color-action)" : "var(--color-bar)"}
        className="transition-[fill] duration-150"
      />
      <Rectangle {...box} fill={`url(#${id}-${bright ? "bright" : "pale"})`} />
    </>
  );
}
