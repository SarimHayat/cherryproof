import { type CSSProperties, useId } from "react";

interface Drawn {
  /** The check mark is drawn when it appears. Only for something that happened just now. */
  draw?: boolean;
}

/** One cherry whose stem and leaf are a check mark: picked, and proven. */
export function Cherry({ className, draw }: Drawn & { className: string }) {
  return (
    <svg aria-hidden viewBox="16 4 212 252" className={`shrink-0 ${className}`}>
      <CherryShape draw={draw} />
    </svg>
  );
}

/** Only the check mark, to put next to something that is already green. */
export function CherryCheck({ className, draw }: Drawn & { className: string }) {
  return (
    <svg aria-hidden viewBox="56 8 160 138" className={`shrink-0 ${className}`}>
      <Check draw={draw} />
    </svg>
  );
}

/** The cherry for use inside another drawing. */
export function CherryShape({ draw }: Drawn) {
  return (
    <g className={draw ? "grow-in" : undefined}>
      <path d={FRUIT} className="fill-leaf" />
      <Check draw={draw} wait={200} />
    </g>
  );
}

/** Without the check mark. */
export const FRUIT = "M118.44 157.67 65.6 104.83A80 80 0 1 0 148 98.56Z";

function Check({ draw, wait = 0 }: Drawn & { wait?: number }) {
  const id = useId();
  return (
    <>
      {draw && (
        // A broad line along the middle uncovers the shape, the way a pen would draw it.
        <mask id={id} maskUnits="userSpaceOnUse" x="40" y="0" width="190" height="160">
          <path
            d="M58 64 111 118C130 84 162 42 218 18"
            pathLength={1}
            fill="none"
            stroke="#fff"
            strokeWidth={62}
            className="pen"
            style={{ "--wait": `${wait}ms` } as CSSProperties}
          />
        </mask>
      )}
      <path
        d="M115.7 140.79 62.86 87.95 81.95 68.86 108.3 95.21C118.73 76.37 155.16 33.35 199.53 14.17L208.47 33.83C164.84 54.65 141.27 87.63 115.7 140.79Z"
        mask={draw ? `url(#${id})` : undefined}
        className="fill-spark"
      />
    </>
  );
}
