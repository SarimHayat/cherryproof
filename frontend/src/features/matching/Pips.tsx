const MOST = 10;

/** One mark for each thing asked for, filled when it was found. The words next to it say it too. */
export function Pips({ found, of }: { found: number; of: number }) {
  if (of > MOST) return null;
  return (
    <span aria-hidden className="flex gap-1">
      {Array.from({ length: of }, (_, index) => (
        <span
          key={index}
          className={`h-3.5 w-1.5 rounded-full ${index < found ? "bg-action" : "bg-control/25"}`}
        />
      ))}
    </span>
  );
}
