/** One cherry whose stem and leaf are a check mark: picked, and proven. */
export function Logo({ onDark = false }: { onDark?: boolean }) {
  return (
    <span className="flex items-center gap-2 text-xl font-bold tracking-tight">
      <svg aria-hidden viewBox="16 4 212 252" className="h-8">
        <path
          d="M118.44 157.67 65.6 104.83A80 80 0 1 0 148 98.56Z"
          className={onDark ? "fill-on-deep" : "fill-action"}
        />
        <path
          d="M115.7 140.79 62.86 87.95 81.95 68.86 108.3 95.21C118.73 76.37 155.16 33.35 199.53 14.17L208.47 33.83C164.84 54.65 141.27 87.63 115.7 140.79Z"
          className="fill-spark"
        />
      </svg>
      Cherryproof
    </span>
  );
}
