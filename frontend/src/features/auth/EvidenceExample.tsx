import { Ask } from "@/features/matching/Ask";

/** A fixed illustration of what the product does. Labelled as an example, never real data. */
export function EvidenceExample() {
  return (
    <figure className="w-full max-w-lg">
      <div className="bg-canvas rounded-2xl p-6 shadow-lifted">
        <p className="mb-1 text-lg font-semibold">What the job asks for</p>
        <ul className="divide-line divide-y">
          <Ask state="found" quote title="Two years building data pipelines in Python">
            Built daily Python pipelines for sales reporting
          </Ask>
          <Ask state="found" quote title="SQL">
            Wrote SQL queries for the weekly sales report
          </Ask>
          <Ask state="none" title="dbt" preferred>
            Not found in the resume
          </Ask>
        </ul>
      </div>
      <figcaption className="text-deep-text mt-4 text-sm">
        Example. Each match points to the line in the resume behind it.
      </figcaption>
    </figure>
  );
}
