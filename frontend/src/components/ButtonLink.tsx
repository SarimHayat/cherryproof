import type { ComponentProps } from "react";
import { Link, type LinkProps } from "react-router";

type Variant = "primary" | "outline";

const look = (variant: Variant) =>
  `tap inline-flex items-center justify-center gap-2 rounded-xl px-4 font-semibold transition-[background-color,color,transform] active:scale-[0.98] ${
    variant === "primary"
      ? "polished bg-action text-on-action hover:bg-action-hover"
      : "rimmed bg-field border border-button-line hover:border-action hover:text-action"
  }`;

export function ButtonLink({
  variant = "primary",
  className = "",
  ...rest
}: LinkProps & { variant?: Variant }) {
  return <Link className={`${look(variant)} ${className}`} {...rest} />;
}

/** Opens something outside Cherryproof, which stays open. The other side is not told from where. */
export function OutsideLink({
  variant = "primary",
  className = "",
  ...rest
}: ComponentProps<"a"> & { variant?: Variant }) {
  return (
    <a
      target="_blank"
      rel="noopener noreferrer"
      className={`${look(variant)} ${className}`}
      {...rest}
    />
  );
}
