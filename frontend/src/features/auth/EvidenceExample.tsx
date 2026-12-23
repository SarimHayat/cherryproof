/** A fixed illustration of what the product does. Labelled as an example, never real data. */
export function EvidenceExample() {
  return (
    <figure className="w-full max-w-lg">
      <div className="bg-panel border-line rounded-2xl border p-5">
        <p className="text-job text-sm font-semibold">The job asks for</p>
        <p className="mt-1.5 text-lg">Two years building data pipelines in Python</p>
      </div>
      <svg aria-hidden viewBox="0 0 100 56" preserveAspectRatio="none" className="link-path h-14 w-full">
        <defs>
          <linearGradient id="link" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="var(--color-job)" />
            <stop offset="1" stopColor="var(--color-candidate)" />
          </linearGradient>
        </defs>
        <path
          d="M64 0 C64 40 18 16 18 56"
          fill="none"
          stroke="url(#link)"
          strokeWidth="2.5"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <div className="bg-panel border-line rounded-2xl border p-5">
        <p className="text-candidate text-sm font-semibold">The resume says</p>
        <p className="text-muted mt-1.5 text-lg">
          <mark className="bg-candidate/25 text-ink rounded px-1 py-0.5">
            Built daily Python pipelines
          </mark>{" "}
          for sales reporting
        </p>
        <p className="text-muted mt-1">Data Engineer, 2021 to 2024</p>
      </div>
      <figcaption className="text-muted mt-4 text-sm">
        Example. Each match points to the line in the resume behind it.
      </figcaption>
    </figure>
  );
}
