import { type ComponentProps, useId } from "react";

interface TextAreaProps extends ComponentProps<"textarea"> {
  label: string;
  error?: string;
}

export function TextArea({ label, error, ...textarea }: TextAreaProps) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-medium">
        {label}
      </label>
      <textarea
        id={id}
        rows={4}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-note` : undefined}
        className={`bg-canvas w-full rounded-lg border px-3 py-2 ${error ? "border-danger" : "border-control"}`}
        {...textarea}
      />
      {error && (
        <p id={`${id}-note`} className="text-danger mt-1.5 text-sm">
          {error}
        </p>
      )}
    </div>
  );
}
