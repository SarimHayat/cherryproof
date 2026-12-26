import { useState } from "react";
import { isWaiting, type Resume } from "./api";

/**
 * How far the server is with the files that are being read, as long as the page is open. Files that
 * were read on an earlier visit do not count. Empty for a single file, whose own row says it all.
 */
export function useBatch(items: Resume[], uploaded: string[]) {
  const [batch, setBatch] = useState({ ids: [] as string[], known: [] as string[], done: true });
  const waiting = items.filter(isWaiting).map(({ id }) => id);
  // A small file can be ready before the list was loaded, so what was just uploaded counts as well.
  const added = items
    .map(({ id }) => id)
    .filter((id) => !batch.ids.includes(id))
    .filter((id) => waiting.includes(id) || (uploaded.includes(id) && !batch.known.includes(id)));
  const done = waiting.length === 0;
  if (added.length > 0 || done !== batch.done) {
    setBatch({
      // After everything was read, the next files are counted on their own.
      ids: batch.done && added.length > 0 ? added : [...batch.ids, ...added],
      known: [...batch.known, ...added],
      done,
    });
  }
  const counted = items.filter(({ id }) => batch.ids.includes(id));
  const total = counted.length;
  if (total < 2) return null;
  const read = counted.filter(({ status }) => status === "processed").length;
  return {
    done,
    share: counted.filter((resume) => !isWaiting(resume)).length / total,
    words: read === total ? `All ${total} read` : `${read} of ${total} read`,
  };
}
