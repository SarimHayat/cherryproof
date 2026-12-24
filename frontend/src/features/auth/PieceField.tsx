import { type ComponentProps, useId, useState } from "react";

interface PieceFieldProps extends Omit<ComponentProps<"input">, "placeholder"> {
  label: string;
  hint?: string;
  error?: string;
}

/** A field in two halves that slide together once it is filled in. See styles/pieces.css. */
export function PieceField({ label, hint, error, type, ...input }: PieceFieldProps) {
  const id = useId();
  const [shown, setShown] = useState(false);
  const note = error ?? hint;
  const secret = type === "password";
  return (
    <div>
      <div className="pieces-row">
        <div className="piece piece-name">
          <label htmlFor={id} className="font-semibold">
            {label}
          </label>
        </div>
        <div className="piece piece-value">
          <div>
            <div>
              <input
                id={id}
                type={secret && shown ? "text" : type}
                // The styles read from this whether anything has been typed.
                placeholder=" "
                aria-invalid={error ? true : undefined}
                aria-describedby={note ? `${id}-note` : undefined}
                className="text-base"
                {...input}
              />
              {secret && (
                <button
                  type="button"
                  aria-label={shown ? "Hide password" : "Show password"}
                  onClick={() => setShown(!shown)}
                  className="text-action px-4 font-semibold -outline-offset-4!"
                >
                  {shown ? "Hide" : "Show"}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
      {note && (
        <p
          id={`${id}-note`}
          className={`mt-2 ${error ? "text-danger font-medium" : "text-muted"}`}
        >
          {note}
        </p>
      )}
    </div>
  );
}
