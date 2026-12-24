import { ArrowUpRight, type LucideIcon } from "lucide-react";
import { Link, type LinkProps } from "react-router";

interface RoundLinkProps extends LinkProps {
  /** What screen readers say, and what shows when the mouse rests on it. */
  label: string;
  icon?: LucideIcon;
}

/** A round link with an arrow, in the corner of a card: open the page behind it. */
export function RoundLink({ label, icon: Icon = ArrowUpRight, ...rest }: RoundLinkProps) {
  return (
    <Link
      aria-label={label}
      title={label}
      className="round-button border-line hover:border-action hover:bg-action hover:text-on-action border"
      {...rest}
    >
      <Icon aria-hidden className="size-4.5" />
    </Link>
  );
}
