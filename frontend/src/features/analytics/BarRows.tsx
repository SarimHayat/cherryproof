import { useId } from "react";
import { useNavigate } from "react-router";
import {
  Bar,
  BarChart,
  type BarShapeProps,
  Tooltip,
  useChartWidth,
  XAxis,
  YAxis,
} from "recharts";
import type { Point } from "./ChartCard";
import { ChartTip, HOVER } from "./ChartTip";
import { HatchDefs, HatchedBar } from "./Hatch";

const ROW_HEIGHT = 48;
const VALUE_SPACE = 48;
const TOP = 10;

interface BarRowsProps {
  title: string;
  points: Point[];
  full?: number;
}

/** Bars that lie down. The name sits above its bar, so long names fit on a phone too. */
export function BarRows({ title, points, full }: BarRowsProps) {
  const navigate = useNavigate();
  const id = useId();
  const longest = full ?? Math.max(1, ...points.map((point) => point.value));
  return (
    <BarChart
      layout="vertical"
      responsive
      data={points}
      title={title}
      margin={{ top: TOP, right: VALUE_SPACE, bottom: 0, left: 0 }}
      style={{ width: "100%", height: points.length * ROW_HEIGHT + TOP }}
    >
      <HatchDefs id={id} />
      <XAxis type="number" hide domain={[0, longest]} />
      <YAxis type="category" dataKey="label" hide allowDuplicatedCategory />
      <Tooltip cursor={HOVER} content={<ChartTip />} isAnimationActive={false} />
      <Bar
        dataKey="value"
        barSize={14}
        shape={({ x, y, width, height }: BarShapeProps) => (
          <HatchedBar id={id} bright {...{ x, y, width, height }} radius={6} />
        )}
        background={full ? { fill: "var(--color-raised)", radius: 6 } : undefined}
        isAnimationActive={false}
        onClick={({ payload }) => {
          const { to } = payload as Point;
          if (to) navigate(to);
        }}
        className={points.some((point) => point.to) ? "cursor-pointer" : undefined}
      />
      <RowLabels points={points} longest={longest} asShare={full !== undefined} />
    </BarChart>
  );
}

interface RowLabelsProps {
  points: Point[];
  longest: number;
  asShare: boolean;
}

/** Recharts gives a bar of zero length no label, so the names and values are written here. */
function RowLabels({ points, longest, asShare }: RowLabelsProps) {
  const width = useChartWidth() ?? 0;
  // SVG text does not wrap or shorten itself. The tooltip and the table have the whole name.
  const room = Math.max(8, Math.floor(width / 8.5));
  return (
    <g pointerEvents="none" fill="var(--color-ink)" fontSize={13.5}>
      {points.map(({ label, value }, row) => {
        const middle = TOP + (row + 0.5) * ROW_HEIGHT;
        const bar = (asShare ? 1 : value / longest) * (width - VALUE_SPACE);
        return (
          <g key={row}>
            <text y={middle - 13}>
              {label.length > room ? `${label.slice(0, room - 1)}…` : label}
            </text>
            <text x={bar && bar + 8} y={middle} dominantBaseline="central" fontWeight={600}>
              {asShare ? `${Math.round(value * 100)}%` : value}
            </text>
          </g>
        );
      })}
    </g>
  );
}
