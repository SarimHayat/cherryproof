/**
 * The whole track stands for what the job asks for, and the filled part for what the resume shows.
 * The number is always written next to it, so screen readers skip the picture.
 */
export function Meter({ share }: { share: number }) {
  return (
    <div aria-hidden className="bg-candidate/20 h-2 overflow-hidden rounded-sm forced-colors:border">
      <div
        className="bg-candidate h-full rounded-sm forced-colors:bg-[Highlight]"
        style={{ width: `${Math.max(0, Math.min(1, share)) * 100}%` }}
      />
    </div>
  );
}
