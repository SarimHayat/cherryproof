/** A symbolon was a token broken in two. The halves fitting together proved a match. */
export function Logo({ onDark = false }: { onDark?: boolean }) {
  return (
    <span className="flex items-center gap-2.5 text-xl font-bold tracking-tight">
      <svg aria-hidden viewBox="-3.2 -.2 35.6 32.6" className="size-7">
        <path
          d="M17 .03A16 16 0 1 0 12 31.5L18 20l-7-9Z"
          className={onDark ? "fill-on-deep" : "fill-action"}
        />
        <path d="M20.5 .65A16 16 0 0 1 15.5 32L21.5 20l-7-9Z" className="fill-spark" />
      </svg>
      Symbolon
    </span>
  );
}
