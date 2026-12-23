import { useState } from "react";

export interface Selection {
  ids: string[];
  has: (id: string) => boolean;
  toggle: (id: string) => void;
  /** Selects all of these, or clears them when all were already selected. */
  toggleAll: (ids: string[]) => void;
  clear: () => void;
}

/** Remembers chosen candidates, also while the recruiter moves between pages or filters. */
export function useSelection(): Selection {
  const [ids, setIds] = useState<string[]>([]);
  return {
    ids,
    has: (id) => ids.includes(id),
    toggle: (id) =>
      setIds((old) => (old.includes(id) ? old.filter((other) => other !== id) : [...old, id])),
    toggleAll: (group) =>
      setIds((old) =>
        group.every((id) => old.includes(id))
          ? old.filter((id) => !group.includes(id))
          : [...new Set([...old, ...group])],
      ),
    clear: () => setIds([]),
  };
}
