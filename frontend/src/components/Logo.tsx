export function Logo() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
      <svg aria-hidden viewBox="4 6 24 20" className="h-6 w-7">
        <path
          d="M10 11h5a5 5 0 0 1 5 5v0a5 5 0 0 0 2 4"
          fill="none"
          strokeWidth="2.5"
          className="stroke-control"
        />
        <circle cx="9" cy="11" r="4" className="fill-job" />
        <circle cx="23" cy="21" r="4" className="fill-candidate" />
      </svg>
      TalentMatch
    </span>
  );
}
