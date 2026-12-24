/** The number is always written next to it, so screen readers skip the picture. */
export function Meter({ share }: { share: number }) {
  return (
    <div aria-hidden className="bg-raised h-2.5 overflow-hidden rounded-full forced-colors:border">
      <div
        className="hatched bg-action h-full rounded-full transition-[width] duration-500 ease-out motion-reduce:transition-none forced-colors:bg-[Highlight]"
        style={{ width: `${Math.max(0, Math.min(1, share)) * 100}%` }}
      />
    </div>
  );
}
