import { LoaderCircle } from "lucide-react";
import type { ComponentProps } from "react";

interface ButtonProps extends ComponentProps<"button"> {
  variant?: "primary" | "outline" | "danger" | "quiet";
  busy?: boolean;
}

const variants = {
  primary: "polished bg-action text-on-action enabled:hover:bg-action-hover",
  outline: "rimmed bg-field border border-button-line enabled:hover:border-action enabled:hover:text-action",
  danger: "bg-field border border-danger/50 text-danger enabled:hover:bg-danger/10",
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
      className={`tap inline-flex items-center justify-center gap-2 rounded-xl px-4 font-semibold transition-[background-color,color,transform] enabled:active:scale-[0.98] disabled:opacity-60 ${variants[variant]} ${className}`}
      {...rest}
    >
      {busy && <LoaderCircle aria-hidden className="size-4 motion-safe:animate-spin" />}
      {children}
    </button>
  );
}
