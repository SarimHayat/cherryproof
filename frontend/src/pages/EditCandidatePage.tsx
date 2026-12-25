import { useState } from "react";
import {
  type Control,
  type FieldErrors,
  useFieldArray,
  useForm,
  type UseFormRegister,
  useWatch,
} from "react-hook-form";
import { useNavigate, useParams } from "react-router";
import { ApiError } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { LeaveGuard } from "@/components/LeaveGuard";
import { LoadFailed, Loading } from "@/components/Loading";
import { BesideSource } from "@/components/SourceText";
import { TextArea } from "@/components/TextArea";
import { TextField } from "@/components/TextField";
import {
  type Candidate,
  type CandidateUpdate,
  useCandidate,
  useEditCandidate,
} from "@/features/candidates/api";
import { useResume } from "@/features/resumes/api";
import { CandidateMissing } from "./CandidatePage";

interface WorkForm {
  entryId?: string;
  title: string;
  company: string;
  start: string;
  end: string;
  is_current: boolean;
  description: string;
}

interface EducationForm {
  entryId?: string;
  degree: string;
  field_of_study: string;
  institution: string;
  start: string;
  end: string;
}

interface ProfileForm {
  full_name: string;
  email: string;
  phone: string;
  location: string;
  summary: string;
  skills: string;
  work_experience: WorkForm[];
  education: EducationForm[];
}

const DATE = {
  pattern: {
    value: /^\s*\d{4}(-(0[1-9]|1[0-2]))?\s*$/,
    message: "Use a year and month, such as 2021-03, or only a year.",
  },
};
const DATE_HINT = "Such as 2021-03, or 2021";

function toForm(candidate: Candidate): ProfileForm {
  const text = (value?: string | null) => value ?? "";
  return {
    full_name: text(candidate.full_name),
    email: text(candidate.email),
    phone: text(candidate.phone),
    location: text(candidate.location),
    summary: text(candidate.summary),
    skills: candidate.skills.map((skill) => skill.name).join("\n"),
    work_experience: candidate.work_experience.map((job) => ({
      entryId: job.id,
      title: text(job.title),
      company: text(job.company),
      start: text(job.start),
      end: text(job.end),
      is_current: job.is_current,
      description: text(job.description),
    })),
    education: candidate.education.map((item) => ({
      entryId: item.id,
      degree: text(item.degree),
      field_of_study: text(item.field_of_study),
      institution: text(item.institution),
      start: text(item.start),
      end: text(item.end),
    })),
  };
}

function toUpdate(form: ProfileForm): CandidateUpdate {
  // An empty box means "not known", which the API stores as null.
  const value = (text: string) => text.trim() || null;
  return {
    full_name: value(form.full_name),
    email: value(form.email),
    phone: value(form.phone),
    location: value(form.location),
    summary: value(form.summary),
    skills: form.skills
      .split("\n")
      .map((skill) => skill.trim())
      .filter(Boolean),
    work_experience: form.work_experience.map((job) => ({
      id: job.entryId ?? null,
      title: value(job.title),
      company: value(job.company),
      start: value(job.start),
      end: job.is_current ? null : value(job.end),
      is_current: job.is_current,
      description: value(job.description),
    })),
    education: form.education.map((item) => ({
      id: item.entryId ?? null,
      degree: value(item.degree),
      field_of_study: value(item.field_of_study),
      institution: value(item.institution),
      start: value(item.start),
      end: value(item.end),
    })),
  };
}

export function EditCandidatePage() {
  const { id = "" } = useParams();
  const candidate = useCandidate(id);
  if (candidate.isPending) return <Loading what="the candidate" />;
  if (candidate.isError) {
    if (candidate.error instanceof ApiError && [404, 422].includes(candidate.error.status)) {
      return <CandidateMissing />;
    }
    return <LoadFailed error={candidate.error} onRetry={candidate.refetch} />;
  }
  return <Editor candidate={candidate.data} />;
}

function Editor({ candidate }: { candidate: Candidate }) {
  const navigate = useNavigate();
  const save = useEditCandidate(candidate.id);
  const [failure, setFailure] = useState<string>();
  const resume = useResume(candidate.resumes.at(-1)?.id);
  // Read once: a background refresh must not overwrite what is being typed.
  const [initial] = useState(() => toForm(candidate));
  const { register, control, handleSubmit, setError, formState } = useForm<ProfileForm>({
    defaultValues: initial,
  });
  const { errors, isSubmitting, isDirty } = formState;

  const submit = handleSubmit(async (form) => {
    setFailure(undefined);
    try {
      await save.mutateAsync(toUpdate(form));
      await navigate(`/candidates/${candidate.id}`, { state: { saved: true } });
    } catch (error) {
      const fields = error instanceof ApiError ? Object.entries(error.fields) : [];
      for (const [name, message] of fields) {
        // A problem with a whole entry is shown at its first box.
        const entry = /^(work_experience|education)\.\d+$/.exec(name);
        const box = entry ? `${name}.${entry[1] === "education" ? "degree" : "title"}` : name;
        setError((box.startsWith("skills") ? "skills" : box) as "full_name", { message });
      }
      setFailure((error as Error).message);
    }
  });

  return (
    <>
      <title>{`Edit ${candidate.full_name ?? "candidate"} | Cherryproof`}</title>
      <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">
        Edit {candidate.full_name ?? "candidate"}
      </h1>
      <LeaveGuard unsaved={isDirty && !isSubmitting} />
      <BesideSource title="Text of the resume" text={resume.data?.extracted_text}>
        <form onSubmit={submit} noValidate className="sheet max-w-3xl space-y-12 p-5 sm:p-7">
          <fieldset className="grid gap-5 sm:grid-cols-2">
            <legend className="mb-4 text-lg font-semibold">Contact</legend>
            <TextField
              label="Full name"
              error={errors.full_name?.message}
              {...register("full_name")}
            />
            <TextField
              label="Email"
              type="email"
              error={errors.email?.message}
              {...register("email")}
            />
            <TextField label="Phone" error={errors.phone?.message} {...register("phone")} />
            <TextField
              label="Location"
              error={errors.location?.message}
              {...register("location")}
            />
          </fieldset>
          <TextArea label="Summary" error={errors.summary?.message} {...register("summary")} />
          <TextArea
            label="Skills, one per line"
            rows={8}
            error={errors.skills?.message}
            {...register("skills")}
          />
          <WorkFields control={control} register={register} errors={errors} />
          <EducationFields control={control} register={register} errors={errors} />
          {failure && <Alert>{failure}</Alert>}
          <div className="flex gap-3">
            <Button type="submit" busy={isSubmitting}>
              Save changes
            </Button>
            <ButtonLink to={`/candidates/${candidate.id}`} variant="outline">
              Cancel
            </ButtonLink>
          </div>
        </form>
      </BesideSource>
    </>
  );
}

interface FieldsProps {
  control: Control<ProfileForm>;
  register: UseFormRegister<ProfileForm>;
  errors: FieldErrors<ProfileForm>;
}

function WorkFields({ control, register, errors }: FieldsProps) {
  const { fields, append, remove } = useFieldArray({ control, name: "work_experience" });
  const jobs = useWatch({ control, name: "work_experience" });
  return (
    <section className="space-y-5">
      <h2 className="text-lg font-semibold">Work experience</h2>
      {fields.map((field, index) => {
        const error = errors.work_experience?.[index];
        const name = `work_experience.${index}` as const;
        return (
          <fieldset key={field.id} className="border-line grid gap-5 rounded-lg border p-5 sm:grid-cols-2">
            <legend className="px-2 font-semibold">Job {index + 1}</legend>
            <TextField
              label="Job title"
              error={error?.title?.message}
              {...register(`${name}.title`, {
                validate: (value, form) =>
                  Boolean(value.trim() || form.work_experience[index]?.company.trim()) ||
                  "Enter a job title or a company.",
              })}
            />
            <TextField
              label="Company"
              error={error?.company?.message}
              {...register(`${name}.company`)}
            />
            <TextField
              label="Start"
              hint={DATE_HINT}
              error={error?.start?.message}
              {...register(`${name}.start`, DATE)}
            />
            {!jobs[index]?.is_current && (
              <TextField
                label="End"
                hint={DATE_HINT}
                error={error?.end?.message}
                {...register(`${name}.end`, DATE)}
              />
            )}
            <label className="flex tap items-center gap-3 sm:col-span-2">
              <input type="checkbox" {...register(`${name}.is_current`)} />
              This is their current job
            </label>
            <div className="sm:col-span-2">
              <TextArea
                label="Description"
                error={error?.description?.message}
                {...register(`${name}.description`)}
              />
            </div>
            <div className="sm:col-span-2">
              <Button variant="danger" onClick={() => remove(index)}>
                Remove job {index + 1}
              </Button>
            </div>
          </fieldset>
        );
      })}
      <Button
        variant="outline"
        onClick={() =>
          append({ title: "", company: "", start: "", end: "", is_current: false, description: "" })
        }
      >
        Add a job
      </Button>
    </section>
  );
}

function EducationFields({ control, register, errors }: FieldsProps) {
  const { fields, append, remove } = useFieldArray({ control, name: "education" });
  return (
    <section className="space-y-5">
      <h2 className="text-lg font-semibold">Education</h2>
      {fields.map((field, index) => {
        const error = errors.education?.[index];
        const name = `education.${index}` as const;
        return (
          <fieldset key={field.id} className="border-line grid gap-5 rounded-lg border p-5 sm:grid-cols-2">
            <legend className="px-2 font-semibold">Education {index + 1}</legend>
            <TextField
              label="Degree"
              error={error?.degree?.message}
              {...register(`${name}.degree`, {
                validate: (value, form) =>
                  Boolean(value.trim() || form.education[index]?.institution.trim()) ||
                  "Enter a degree or an institution.",
              })}
            />
            <TextField
              label="Field of study"
              error={error?.field_of_study?.message}
              {...register(`${name}.field_of_study`)}
            />
            <div className="sm:col-span-2">
              <TextField
                label="Institution"
                error={error?.institution?.message}
                {...register(`${name}.institution`)}
              />
            </div>
            <TextField
              label="Start"
              hint={DATE_HINT}
              error={error?.start?.message}
              {...register(`${name}.start`, DATE)}
            />
            <TextField
              label="End"
              hint={DATE_HINT}
              error={error?.end?.message}
              {...register(`${name}.end`, DATE)}
            />
            <div className="sm:col-span-2">
              <Button variant="danger" onClick={() => remove(index)}>
                Remove education {index + 1}
              </Button>
            </div>
          </fieldset>
        );
      })}
      <Button
        variant="outline"
        onClick={() =>
          append({ degree: "", field_of_study: "", institution: "", start: "", end: "" })
        }
      >
        Add education
      </Button>
    </section>
  );
}
