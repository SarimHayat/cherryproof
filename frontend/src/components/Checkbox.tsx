import type { ComponentProps } from "react";

/** The label gives it a comfortable size to tap. */
export function Checkbox({ children, className = "", ...input }: ComponentProps<"input">) {
  return (
    <label className={`inline-flex min-h-11 cursor-pointer items-center gap-3 ${className}`}>
      <input type="checkbox" className="accent-action size-5 shrink-0" {...input} />
      {children}
    </label>
  );
}
