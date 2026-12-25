import type { ReactNode } from "react";

const TICKS = 21;

interface GaugeProps {
  share: number;
  children: ReactNode;
  className?: string;
}

/** Half a clock of short bars, filled as far as the share. The number is written in the middle. */
export function Gauge({ share, children, className = "" }: GaugeProps) {
  const filled = Math.round(Math.max(0, Math.min(1, share)) * TICKS);
  return (
    <div className={`relative mx-auto w-full max-w-60 ${className}`}>
      <svg aria-hidden viewBox="0 0 200 108" className="block w-full">
        {Array.from({ length: TICKS }, (_, tick) => (
          <rect
            key={tick}
            x="4"
            y="96"
            width="27"
            height="9"
            rx="3.5"
            transform={`rotate(${(180 / (TICKS - 1)) * tick} 100 100.5)`}
            className={
              tick < filled
                ? "fill-action forced-colors:fill-[Highlight]"
                : "fill-bar forced-colors:fill-[GrayText]"
            }
          />
        ))}
      </svg>
      <div className="absolute inset-x-0 bottom-0 text-center">{children}</div>
    </div>
  );
}
