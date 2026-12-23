import { Link, type LinkProps } from "react-router";

export function ButtonLink({
  variant = "primary",
  className = "",
  ...rest
}: LinkProps & { variant?: "primary" | "outline" }) {
  const look =
    variant === "primary"
      ? "bg-action text-white hover:bg-action-hover"
      : "border border-control hover:bg-raised";
  return (
    <Link
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 font-semibold transition-colors ${look} ${className}`}
      {...rest}
    />
  );
}
