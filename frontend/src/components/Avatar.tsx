const sizes = {
  small: "size-7 text-[0.6875rem]",
  medium: "size-10 text-sm",
  large: "size-14 text-lg",
};
const tones = {
  plain: "bg-badge text-on-badge",
  shortlist: "bg-shortlist text-on-shortlist ring-shortlist-ring ring-1 ring-inset",
  maybe: "bg-maybe text-on-maybe ring-maybe-ring ring-1 ring-inset",
  no: "bg-canvas text-muted ring-1 ring-inset ring-control/50",
};

interface AvatarProps {
  name: string | null;
  size?: keyof typeof sizes;
  /** The decision about this person, which is always written in words nearby. */
  tone?: keyof typeof tones | null;
}

/** Initials in a circle. The name is always next to it, so screen readers skip it. */
export function Avatar({ name, size = "medium", tone }: AvatarProps) {
  return (
    <span
      aria-hidden
      className={`grid shrink-0 place-content-center rounded-full font-semibold transition-colors select-none ${sizes[size]} ${tones[tone ?? "plain"]}`}
    >
      {initials(name)}
    </span>
  );
}

function initials(name: string | null): string {
  const words = name?.split(/\s+/).filter(Boolean) ?? [];
  const picked = words.length > 1 ? [words[0]!, words.at(-1)!] : words;
  return picked.map((word) => [...word][0]!.toUpperCase()).join("") || "?";
}
