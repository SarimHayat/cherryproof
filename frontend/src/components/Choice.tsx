import { useId } from "react";

interface ChoiceProps<T extends string> {
  /** Read out by screen readers. */
  label: string;
  options: Record<T, string>;
  value: T;
  onChange: (value: T) => void;
}

/** A few options in one row, of which one is chosen. A phone shows them in two columns. */
export function Choice<T extends string>({ label, options, value, onChange }: ChoiceProps<T>) {
  const name = useId();
  return (
    <fieldset className="bg-panel grid grid-cols-2 gap-1 rounded-3xl p-1 sm:w-fit sm:grid-flow-col sm:grid-cols-none">
      <legend className="sr-only">{label}</legend>
      {(Object.entries(options) as [T, string][]).map(([option, text]) => (
        <label
          key={option}
          className="tap hover:bg-raised has-checked:bg-action has-checked:text-on-action has-focus-visible:outline-action relative flex cursor-pointer items-center justify-center rounded-full px-4 text-center font-medium transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 forced-colors:has-checked:outline-2 forced-colors:has-checked:-outline-offset-2"
        >
          <input
            type="radio"
            name={name}
            className="sr-only"
            checked={value === option}
            onChange={() => onChange(option)}
          />
          {text}
        </label>
      ))}
    </fieldset>
  );
}
