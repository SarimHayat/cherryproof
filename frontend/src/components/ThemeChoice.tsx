import { Monitor, Moon, Sun } from "lucide-react";
import { useId } from "react";
import { chooseTheme, useTheme } from "@/theme";

const choices = [
  { theme: "light", label: "Light", icon: Sun },
  { theme: "dark", label: "Dark", icon: Moon },
  { theme: "device", label: "Same as my device", icon: Monitor },
] as const;

/** Light, dark or whatever the device uses. */
export function ThemeChoice() {
  const chosen = useTheme();
  const name = useId();
  return (
    <fieldset className="bg-raised grid max-w-lg gap-1 rounded-xl p-1 sm:grid-cols-[1fr_1fr_1.6fr]">
      <legend className="sr-only">Appearance</legend>
      {choices.map(({ theme, label, icon: Icon }) => (
        <label
          key={theme}
          className="tap bg-canvas hover:text-action has-checked:bg-action has-checked:text-on-action has-focus-visible:outline-action relative flex cursor-pointer items-center justify-center gap-2 rounded-lg px-3 font-semibold shadow-xs transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2"
        >
          <input
            type="radio"
            name={name}
            className="sr-only"
            checked={chosen === theme}
            onChange={() => chooseTheme(theme)}
          />
          <Icon aria-hidden className="size-4.5 shrink-0" />
          {label}
        </label>
      ))}
    </fieldset>
  );
}
