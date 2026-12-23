import { LoaderCircle } from "lucide-react";
import type { ComponentProps } from "react";

interface ButtonProps extends ComponentProps<"button"> {
  variant?: "primary" | "outline" | "danger" | "quiet";
  busy?: boolean;
}

const variants = {
  primary: "bg-action text-white enabled:hover:bg-action-hover",
  outline: "border border-control enabled:hover:bg-raised",
  danger: "border border-danger/60 text-danger enabled:hover:bg-danger/10",
  quiet: "text-muted enabled:hover:bg-raised enabled:hover:text-ink",
};

export function Button({
  variant = "primary",
  busy = false,
  type = "button",
  className = "",
  children,
  disabled,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 font-semibold transition-colors disabled:opacity-60 ${variants[variant]} ${className}`}
      {...rest}
    >
      {busy && <LoaderCircle aria-hidden className="size-4 motion-safe:animate-spin" />}
      {children}
    </button>
  );
}
