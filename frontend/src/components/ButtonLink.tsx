import { Link, type LinkProps } from "react-router";

export function ButtonLink({
  variant = "primary",
  className = "",
  ...rest
}: LinkProps & { variant?: "primary" | "outline" }) {
  const look =
    variant === "primary"
      ? "bg-action text-white hover:bg-action-hover"
      : "border border-control/60 hover:bg-panel";
  return (
    <Link
      className={`tap inline-flex items-center justify-center gap-2 rounded-lg px-3.5 font-medium transition-colors ${look} ${className}`}
      {...rest}
    />
  );
}
