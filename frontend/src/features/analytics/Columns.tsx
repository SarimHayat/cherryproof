import { useNavigate } from "react-router";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";
import type { Point } from "./ChartCard";
import { ChartTip, HOVER } from "./ChartTip";

const TICK = { fill: "var(--color-muted)", fontSize: 13 };

/** Upright bars for things with an order, such as weeks or ranges. */
export function Columns({ title, points }: { title: string; points: Point[] }) {
  const navigate = useNavigate();
  return (
    <BarChart
      responsive
      data={points}
      title={title}
      margin={{ top: 8, right: 4, bottom: 0, left: 0 }}
      style={{ width: "100%", height: 260 }}
    >
      <CartesianGrid vertical={false} stroke="var(--color-line)" />
      <XAxis
        dataKey="label"
        tick={TICK}
        tickLine={false}
        axisLine={{ stroke: "var(--color-control)" }}
        interval={points.length > 5 ? "equidistantPreserveStart" : 0}
        minTickGap={8}
      />
      <YAxis tick={TICK} tickLine={false} axisLine={false} allowDecimals={false} width={36} />
      <Tooltip cursor={HOVER} content={<ChartTip />} isAnimationActive={false} />
      <Bar
        dataKey="value"
        maxBarSize={44}
        radius={[6, 6, 0, 0]}
        fill="var(--color-action)"
        isAnimationActive={false}
        onClick={({ payload }) => {
          const { to } = payload as Point;
          if (to) navigate(to);
        }}
        className={points.some((point) => point.to) ? "cursor-pointer" : undefined}
      />
    </BarChart>
  );
}
