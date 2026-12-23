import { Ask } from "@/features/matching/Ask";

/** A fixed illustration of what the product does. Labelled as an example, never real data. */
export function EvidenceExample() {
  return (
    <figure className="w-full max-w-lg">
      <div className="bg-canvas border-line rounded-lg border px-5 py-4">
        <p className="mb-1 font-semibold">What the job asks for</p>
        <ul className="divide-line divide-y">
          <Ask state="found" title="Two years building data pipelines in Python">
            Built daily Python pipelines for sales reporting
          </Ask>
          <Ask state="found" title="SQL">
            Wrote SQL queries for the weekly sales report
          </Ask>
          <Ask state="none" title="dbt" preferred>
            Not found in the resume
          </Ask>
        </ul>
      </div>
      <figcaption className="text-muted mt-3 text-sm">
        Example. Each match points to the line in the resume behind it.
      </figcaption>
    </figure>
  );
}
