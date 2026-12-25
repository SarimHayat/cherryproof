import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { LeaveGuard } from "@/components/LeaveGuard";
import { LoadFailed, Loading } from "@/components/Loading";
import { TextField } from "@/components/TextField";
import {
  COMPONENT_NAMES,
  COMPONENTS,
  type ComponentName,
  useChangeScoring,
  useScoring,
  type Weights,
} from "@/features/matching/api";

type Form = Record<ComponentName, string>;

const toForm = (weights: Weights) =>
  Object.fromEntries(COMPONENT_NAMES.map((name) => [name, String(weights[name])])) as Form;

/** Null when any field is not a whole number from 0 to 100. */
function toWeights(form: Form): Weights | null {
  const valid = COMPONENT_NAMES.every((name) => /^\s*(\d{1,2}|100)\s*$/.test(form[name]));
  if (!valid) return null;
  return Object.fromEntries(COMPONENT_NAMES.map((name) => [name, Number(form[name])])) as Weights;
}

export function ScoringPage() {
  const settings = useScoring();
  return (
    <>
      <title>Scoring weights | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Scoring weights</h1>
      <p className="text-muted max-w-2xl">
        Decide how much each part counts in every score. The defaults are a starting point. They
        have not been validated as a way to choose people.
      </p>
      {settings.isPending && <Loading what="your weights" />}
      {settings.isError && <LoadFailed error={settings.error} onRetry={settings.refetch} />}
      {settings.data && (
        <WeightsForm weights={settings.data.weights} defaults={settings.data.defaults} />
      )}
    </>
  );
}

function WeightsForm({ weights, defaults }: { weights: Weights; defaults: Weights }) {
  const change = useChangeScoring();
  const [saved, setSaved] = useState(false);
  const { register, handleSubmit, reset, control, formState } = useForm<Form>({
    defaultValues: toForm(weights),
  });
  const form = useWatch({ control }) as Form;
  const current = toWeights(form);
  // Not the "dirty" of the form: filling in the defaults changes what the form started with.
  const unsaved = COMPONENT_NAMES.some((name) => form[name].trim() !== String(weights[name]));
  const total = current && COMPONENT_NAMES.reduce((sum, name) => sum + current[name], 0);

  const submit = handleSubmit((form) => {
    const next = toWeights(form);
    if (!next || total !== 100) return;
    change.mutate(next, {
      onSuccess: (settings) => {
        reset(toForm(settings.weights));
        setSaved(true);
      },
    });
  });

  return (
    <form
      onSubmit={submit}
      onChange={() => setSaved(false)}
      noValidate
      className="sheet max-w-2xl space-y-6 p-5 sm:p-7"
    >
      <LeaveGuard unsaved={unsaved && !change.isPending} />
      {COMPONENT_NAMES.map((name) => (
        <TextField
          key={name}
          label={`${COMPONENTS[name].label} (%)`}
          hint={COMPONENTS[name].about}
          error={formState.errors[name]?.message}
          inputMode="numeric"
          {...register(name, {
            validate: (value) =>
              /^\s*(\d{1,2}|100)\s*$/.test(value) || "Use a whole number from 0 to 100.",
          })}
        />
      ))}
      <p role="status" className={total === 100 ? "" : "text-warning"}>
        {total === null
          ? "Enter a whole number for every part."
          : total === 100
            ? "Total: 100%"
            : `Total: ${total}%. It must be 100% to save.`}
      </p>
      {change.isError && <Alert>{change.error.message}</Alert>}
      {saved && (
        <p role="status" className="text-found font-medium">
          Weights saved. Update the scores of each job to use them.
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={change.isPending} disabled={total !== null && total !== 100}>
          Save weights
        </Button>
        <Button
          variant="outline"
          onClick={() => {
            reset(toForm(defaults));
            setSaved(false);
          }}
        >
          Fill in the defaults
        </Button>
      </div>
    </form>
  );
}
