import type { TooltipContentProps } from "recharts";
import type { Point } from "./ChartCard";

/** The number first, because that is what the reader is looking for. */
export function ChartTip({ active, payload }: Partial<TooltipContentProps>) {
  const point = payload?.[0]?.payload as Point | undefined;
  if (!active || !point) return null;
  return (
    <div className="bg-canvas shadow-lifted max-w-64 rounded-lg px-3 py-2 text-sm">
      <p className="font-semibold">{point.text}</p>
      <p className="text-muted wrap-anywhere">{point.label}</p>
    </div>
  );
}

export const HOVER = { fill: "var(--color-raised)" };
