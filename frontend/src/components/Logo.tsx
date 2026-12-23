/** A symbolon was a token broken in two. The halves fitting together proved a match. */
export function Logo() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
      <svg aria-hidden viewBox="0 0 32 32" className="size-6">
        <circle cx="16" cy="16" r="16" className="fill-action" />
        <path
          d="M19 0 13 11l7 9-6 12"
          fill="none"
          strokeWidth="3"
          strokeLinejoin="round"
          className="stroke-panel"
        />
      </svg>
      Symbolon
    </span>
  );
}
