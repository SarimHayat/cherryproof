import { Link, type LinkProps } from "react-router";

export function ButtonLink({
  variant = "primary",
  className = "",
  ...rest
}: LinkProps & { variant?: "primary" | "outline" }) {
  const look =
    variant === "primary"
      ? "bg-action text-on-action shadow-xs hover:bg-action-hover"
      : "bg-canvas border border-control/50 hover:border-action hover:text-action";
  return (
    <Link
      className={`tap inline-flex items-center justify-center gap-2 rounded-lg px-3.5 font-semibold transition-[background-color,color,transform] active:scale-[0.98] ${look} ${className}`}
      {...rest}
    />
  );
}
