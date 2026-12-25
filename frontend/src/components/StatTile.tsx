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
      className={`sheet relative flex min-w-0 flex-col p-4 sm:p-5 compact:grid compact:grid-cols-[auto_minmax(0,1fr)] compact:content-center compact:items-center compact:gap-x-3.5 compact:px-4.5 compact:py-3 ${to ? "hover:border-action/60 hover:bg-panel transition-colors" : ""}`}
    >
      <Icon aria-hidden strokeWidth={1.75} className="mb-3 size-7 compact:mb-0" />
      <p className="flex grow flex-col">
        <span className="min-h-9 text-[1.75rem] leading-9 font-semibold tracking-tight wrap-anywhere compact:min-h-7 compact:text-2xl compact:leading-7">
          {typeof value === "number" ? value.toLocaleString("en") : value}
        </span>{" "}
        <span className="text-muted mt-1.5 text-sm compact:mt-0">
          {to ? (
            <Link to={to} className="after:absolute after:inset-0 after:rounded-[1.25rem]">
              {label}
            </Link>
          ) : (
            label
          )}
        </span>
      </p>
      {note && <p className="text-muted mt-1 text-sm compact:col-start-2 compact:mt-0">{note}</p>}
    </li>
  );
}

export function StatTiles({ children }: { children: ReactNode }) {
  return <ul className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4 compact:gap-3">{children}</ul>;
}
