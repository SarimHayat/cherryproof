import { useId } from "react";
import { useNavigate } from "react-router";
import {
  Bar,
  BarChart,
  type BarShapeProps,
  CartesianGrid,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Point } from "./ChartCard";
import { ChartTip } from "./ChartTip";
import { HatchDefs, HatchedBar } from "./Hatch";

const TICK = { fill: "var(--color-muted)", fontSize: 12 };

/** Upright bars for things with an order, such as weeks or ranges. */
export function Columns({ title, points }: { title: string; points: Point[] }) {
  const navigate = useNavigate();
  const id = useId();
  const most = Math.max(...points.map((point) => point.value));
  const chosen = points.some((point) => point.bright !== undefined);
  const drawBar = ({ x, y, width, height, index, isActive }: BarShapeProps) => {
    const { value = 0, bright: marked } = points[index] ?? {};
    const bright = isActive || (chosen ? Boolean(marked) : value === most);
    return (
      <g>
        <HatchedBar id={id} bright={bright} {...{ x, y, width, height }} radius={8} />
        {value > 0 && (
          <text
            x={Number(x) + Number(width) / 2}
            y={Number(y) - 7}
            textAnchor="middle"
            fontSize={12}
            fontWeight={600}
            fill={bright ? "var(--color-ink)" : "var(--color-muted)"}
          >
            {value}
          </text>
        )}
      </g>
    );
  };
  return (
    <BarChart
      responsive
      data={points}
      title={title}
      margin={{ top: 22, right: 4, bottom: 0, left: 0 }}
      barCategoryGap="12%"
      style={{ width: "100%", height: 260 }}
    >
      <HatchDefs id={id} />
      <CartesianGrid vertical={false} stroke="var(--color-line)" strokeDasharray="2 5" />
      <XAxis
        dataKey="label"
        tick={TICK}
        tickLine={false}
        axisLine={false}
        tickMargin={8}
        interval={points.length > 5 ? "equidistantPreserveStart" : 0}
        minTickGap={8}
      />
      <YAxis tick={TICK} tickLine={false} axisLine={false} allowDecimals={false} width={32} />
      <Tooltip cursor={false} content={<ChartTip />} isAnimationActive={false} />
      <Bar
        dataKey="value"
        maxBarSize={72}
        shape={drawBar}
        activeBar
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
