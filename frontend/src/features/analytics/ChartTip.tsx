import type { TooltipContentProps } from "recharts";
import type { Point } from "./ChartCard";

/** The number first, because that is what the reader is looking for. */
export function ChartTip({ active, payload }: Partial<TooltipContentProps>) {
  const point = payload?.[0]?.payload as Point | undefined;
  if (!active || !point) return null;
  return (
    <div className="bg-raised border-control max-w-64 rounded-lg border px-3 py-2 text-sm shadow-lg shadow-black/40">
      <p className="font-semibold">{point.text}</p>
      <p className="text-muted wrap-anywhere">{point.label}</p>
    </div>
  );
}

export const HOVER = { fill: "var(--color-raised)" };
