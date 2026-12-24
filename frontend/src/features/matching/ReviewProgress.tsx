import type { components } from "@/api/schema";

type Counts = components["schemas"]["DecisionCounts"];

const PARTS = [
  ["shortlist", "bg-action"],
  ["maybe", "bg-spark"],
  ["no", "bg-control"],
] as const;

/** How many people are decided about for one job. The bar says the same as the words. */
export function ReviewProgress({ decisions }: { decisions: Counts }) {
  const { none, shortlist, maybe, no } = decisions;
  const total = none + shortlist + maybe + no;
  if (total === 0) return <p className="text-muted text-sm">Nobody compared yet</p>;
  const words = [
    none > 0 ? `${none} of ${total} to review` : `All ${total} reviewed`,
    shortlist > 0 && `${shortlist} on the shortlist`,
    maybe > 0 && `${maybe} maybe`,
    no > 0 && `${no} no`,
  ];
  return (
    <div className="space-y-2">
      <p className="text-sm">{words.filter(Boolean).join(", ")}</p>
      <div
        aria-hidden
        className="bg-raised flex h-5 gap-0.5 overflow-hidden rounded-md"
      >
        {PARTS.map(
          ([part, colour]) =>
            decisions[part] > 0 && (
              <span
                key={part}
                className={`hatched ${colour}`}
                style={{ width: `${(100 * decisions[part]) / total}%` }}
              />
            ),
        )}
      </div>
    </div>
  );
}
