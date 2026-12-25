import { useEffect, useRef } from "react";
import { Link } from "react-router";

interface ListTabsProps {
  label: string;
  tabs: { name: string; label: string; count: number; search: string }[];
  chosen: string;
  /** Choosing another tab does not add a step to the browser's "back". */
  replace?: boolean;
  className?: string;
}

/** Links to a few lists in one row. A small screen scrolls it, and the chosen one stays in view. */
export function ListTabs({ label, tabs, chosen, replace, className = "" }: ListTabsProps) {
  const row = useRef<HTMLElement>(null);
  useEffect(() => {
    const link = row.current?.querySelector<HTMLElement>("[aria-current=true]");
    if (!row.current || !link) return;
    row.current.scrollLeft = link.offsetLeft - (row.current.clientWidth - link.offsetWidth) / 2;
  }, [chosen]);
  return (
    <nav
      ref={row}
      aria-label={label}
      className={`bg-panel edge-fade relative flex gap-1 overflow-x-auto rounded-full p-1 compact:p-[0.2rem] [scrollbar-width:none] max-sm:text-sm ${className}`}
    >
      {tabs.map((tab) => (
        <Link
          key={tab.name}
          to={{ search: tab.search }}
          replace={replace}
          preventScrollReset
          aria-current={tab.name === chosen}
          className="hover:bg-raised aria-[current=true]:bg-action aria-[current=true]:text-on-action tap inline-flex shrink-0 items-center gap-1.5 rounded-full px-4 compact:px-[0.6rem] compact:pointer-fine:min-h-8 transition-colors focus-visible:-outline-offset-2 aria-[current=true]:font-medium aria-[current=true]:focus-visible:-outline-offset-4 aria-[current=true]:focus-visible:outline-on-action"
        >
          {tab.label}{" "}
          {/* Paler, but not on the chosen one: its colours have no contrast to spare. */}
          <span className={tab.name === chosen ? undefined : "text-muted"}>{tab.count}</span>
        </Link>
      ))}
    </nav>
  );
}
