import { Monitor, Moon, Sun } from "lucide-react";
import { useId } from "react";
import { chooseTheme, useTheme } from "@/theme";

const choices = [
  { theme: "light", label: "Light", icon: Sun },
  { theme: "dark", label: "Dark", icon: Moon },
  { theme: "device", label: "Same as my device", icon: Monitor },
] as const;

const looks = {
  full: {
    group: "bg-raised max-w-lg sm:grid-cols-[1fr_1fr_1.6fr]",
    choice:
      "bg-canvas hover:text-action has-checked:bg-action has-checked:text-on-action has-focus-visible:outline-action font-semibold shadow-xs",
  },
  compact: {
    group: "bg-deep-raised/50 grid-cols-3",
    choice:
      "text-deep-text hover:text-on-deep has-checked:bg-deep-raised has-checked:text-on-deep has-focus-visible:outline-spark",
  },
};

/** Light, dark or whatever the device uses. Compact shows only pictures, for the side panel. */
export function ThemeChoice({ compact = false }: { compact?: boolean }) {
  const chosen = useTheme();
  const name = useId();
  const look = looks[compact ? "compact" : "full"];
  return (
    <fieldset className={`grid gap-1 rounded-xl p-1 ${look.group}`}>
      <legend className="sr-only">Appearance</legend>
      {choices.map(({ theme, label, icon: Icon }) => (
        <label
          key={theme}
          title={compact ? label : undefined}
          className={`tap relative flex cursor-pointer items-center justify-center gap-2 rounded-lg px-3 transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 ${look.choice}`}
        >
          <input
            type="radio"
            name={name}
            className="sr-only"
            checked={chosen === theme}
            onChange={() => chooseTheme(theme)}
          />
          <Icon aria-hidden className="size-4.5 shrink-0" />
          <span className={compact ? "sr-only" : undefined}>{label}</span>
        </label>
      ))}
    </fieldset>
  );
}
