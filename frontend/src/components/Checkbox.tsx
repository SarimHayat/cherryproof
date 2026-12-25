import type { ComponentProps } from "react";

/**
 * The label gives it a comfortable size to tap. Without words next to it, that is also the width.
 * The space around it stays the same, so nothing moves.
 */
export function Checkbox({ children, className = "", ...input }: ComponentProps<"input">) {
  const alone = "relative pointer-coarse:-mx-[0.8125rem] pointer-coarse:w-11 pointer-coarse:justify-center";
  return (
    <label
      className={`inline-flex tap cursor-pointer items-center gap-3 ${children ? "" : alone} ${className}`}
    >
      <input type="checkbox" {...input} />
      {children}
    </label>
  );
}
