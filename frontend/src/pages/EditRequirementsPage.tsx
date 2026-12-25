import { useState } from "react";
import {
  type Control,
  type FieldErrors,
  useFieldArray,
  useForm,
  type UseFormRegister,
} from "react-hook-form";
import { useNavigate } from "react-router";
import { ApiError } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { LeaveGuard } from "@/components/LeaveGuard";
import { SelectField } from "@/components/SelectField";
import { BesideSource } from "@/components/SourceText";
import { TextArea } from "@/components/TextArea";
import { TextField } from "@/components/TextField";
import { type Job, useEditRequirements } from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";
import {
  type RequirementsForm,
  ROW_KINDS,
  toForm,
  toRequirements,
} from "@/features/jobs/requirementsForm";

export function EditRequirementsPage() {
  return <JobLoader>{(job) => <Editor job={job} />}</JobLoader>;
}

function Editor({ job }: { job: Job }) {
  const navigate = useNavigate();
  const save = useEditRequirements(job.id);
  const [failure, setFailure] = useState<string>();
  // Read once: a background refresh must not overwrite what is being typed.
  const [initial] = useState(() => toForm(job));
  const { register, control, handleSubmit, setError, formState } = useForm<RequirementsForm>({
    defaultValues: initial,
  });
  const { errors, isSubmitting, isDirty } = formState;

  const submit = handleSubmit(async (form) => {
    setFailure(undefined);
    const { requirements, boxes } = toRequirements(form, job);
    try {
      await save.mutateAsync(requirements);
      await navigate(`/jobs/${job.id}`, { state: { saved: true } });
    } catch (error) {
      const fields = error instanceof ApiError ? Object.entries(error.fields) : [];
      for (const [name, message] of fields) {
        const box = boxes[Number(/^requirements\.(\d+)/.exec(name)?.[1])];
        if (box) setError(box as "responsibilities", { message });
      }
      setFailure((error as Error).message);
    }
  });

  return (
    <>
      <title>{`Requirements for ${job.title} | Cherryproof`}</title>
      <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">
        Requirements for {job.title}
      </h1>
      <LeaveGuard unsaved={isDirty && !isSubmitting} />
      <BesideSource title="Job description" text={job.description}>
        <form onSubmit={submit} noValidate className="sheet max-w-3xl space-y-12 p-5 sm:p-7">
          <section className="space-y-5">
            <h2 className="text-lg font-semibold">Skills</h2>
            <p className="text-muted">
              Write one skill per line. When either of two is enough, write them together, such as
              “React or Angular”.
            </p>
            <div className="grid gap-5 sm:grid-cols-2">
              <TextArea
                label="Required skills"
                rows={9}
                error={errors.required_skills?.message}
                {...register("required_skills")}
              />
              <TextArea
                label="Preferred skills"
                rows={9}
                error={errors.preferred_skills?.message}
                {...register("preferred_skills")}
              />
            </div>
          </section>
          {ROW_KINDS.map((kind) => (
            <Rows key={kind} kind={kind} control={control} register={register} errors={errors} />
          ))}
          <TextArea
            label="Responsibilities, one per line"
            rows={8}
            error={errors.responsibilities?.message}
            {...register("responsibilities")}
          />
          {failure && <Alert>{failure}</Alert>}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" busy={isSubmitting}>
              Save changes
            </Button>
            <ButtonLink to={`/jobs/${job.id}`} variant="outline">
              Cancel
            </ButtonLink>
          </div>
        </form>
      </BesideSource>
    </>
  );
}

const WORDING = {
  experience: { title: "Experience", one: "experience" },
  education: { title: "Education", one: "education" },
  technical: { title: "Technical and other requirements", one: "requirement" },
};

interface RowsProps {
  kind: (typeof ROW_KINDS)[number];
  control: Control<RequirementsForm>;
  register: UseFormRegister<RequirementsForm>;
  errors: FieldErrors<RequirementsForm>;
}

function Rows({ kind, control, register, errors }: RowsProps) {
  const { fields, append, remove } = useFieldArray({ control, name: kind });
  const { title, one } = WORDING[kind];
  return (
    <section className="space-y-5">
      <h2 className="text-lg font-semibold">{title}</h2>
      {fields.map((field, index) => {
        const error = errors[kind]?.[index];
        const name = `${kind}.${index}` as const;
        const label = `${one[0]?.toUpperCase()}${one.slice(1)} ${index + 1}`;
        return (
          <fieldset
            key={field.id}
            className="border-line grid gap-5 rounded-lg border p-5 sm:grid-cols-2"
          >
            <legend className="px-2 font-semibold">{label}</legend>
            <div className="sm:col-span-2">
              <TextField
                label="Description"
                error={error?.text?.message}
                {...register(`${name}.text`, {
                  validate: (value) => Boolean(value.trim()) || "Describe this, or remove it.",
                })}
              />
            </div>
            {kind === "experience" && (
              <>
                <TextField
                  label="Minimum years"
                  inputMode="decimal"
                  hint="Such as 3 or 1.5"
                  error={error?.years?.message}
                  {...register(`${name}.years`, {
                    validate: (value) =>
                      !value.trim() ||
                      (/^\s*\d{1,2}([.][05])?\s*$/.test(value) && Number(value) <= 60) ||
                      "Use a number from 0 to 60, in steps of 0.5.",
                  })}
                />
                <TextField
                  label="Skills these years apply to"
                  hint="Separate with commas. Leave empty for any relevant work"
                  error={error?.skills?.message}
                  {...register(`${name}.skills`)}
                />
              </>
            )}
            <SelectField label="Importance" {...register(`${name}.importance`)}>
              <option value="required">Required</option>
              <option value="preferred">Preferred</option>
            </SelectField>
            <div className="flex items-end sm:justify-end">
              <Button variant="danger" onClick={() => remove(index)}>
                Remove {label.toLowerCase()}
              </Button>
            </div>
          </fieldset>
        );
      })}
      <Button
        variant="outline"
        onClick={() => append({ text: "", importance: "required", years: "", skills: "" })}
      >
        Add {kind === "technical" ? "a requirement" : one}
      </Button>
    </section>
  );
}
