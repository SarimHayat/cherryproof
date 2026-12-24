import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

interface StatTileProps {
  icon: LucideIcon;
  /** Nothing yet while it loads, so the tile keeps its place. */
  value: number | string | undefined;
  label: string;
  note?: ReactNode;
  to?: string;
}

/** One number with what it counts. With an address, the whole tile leads to what was counted. */
export function StatTile({ icon: Icon, value, label, note, to }: StatTileProps) {
  return (
    <li
      className={`sheet relative flex min-w-0 flex-col p-4 sm:p-5 ${to ? "hover:border-action/60 hover:bg-panel transition-colors" : ""}`}
    >
      <Icon aria-hidden strokeWidth={1.75} className="mb-3 size-7" />
      <p className="flex grow flex-col">
        <span className="min-h-9 text-[1.75rem] leading-9 font-semibold tracking-tight wrap-anywhere">
          {typeof value === "number" ? value.toLocaleString("en") : value}
        </span>{" "}
        <span className="text-muted mt-1.5 text-sm">
          {to ? (
            <Link to={to} className="after:absolute after:inset-0 after:rounded-[1.25rem]">
              {label}
            </Link>
          ) : (
            label
          )}
        </span>
      </p>
      {note && <p className="text-muted mt-1 text-sm">{note}</p>}
    </li>
  );
}

export function StatTiles({ children }: { children: ReactNode }) {
  return <ul className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">{children}</ul>;
}
