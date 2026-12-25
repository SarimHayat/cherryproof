import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router";
import { ApiError } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { LeaveGuard } from "@/components/LeaveGuard";
import { TextArea } from "@/components/TextArea";
import { TextField } from "@/components/TextField";
import { type Job, useCreateJob, useEditJob } from "@/features/jobs/api";
import { JobLoader } from "@/features/jobs/JobLoader";

interface JobForm {
  title: string;
  description: string;
}

const MAX_DESCRIPTION = 20_000;

export function NewJobPage() {
  const create = useCreateJob();
  return (
    <>
      <title>Add a job | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Add a job</h1>
      <JobFields
        initial={{ title: "", description: "" }}
        titleHint="Leave empty to read it from the description"
        submitLabel="Read requirements"
        cancelTo="/jobs"
        save={(form) =>
          create.mutateAsync({ title: form.title.trim() || null, description: form.description })
        }
      />
    </>
  );
}

export function EditJobPage() {
  return <JobLoader>{(job) => <EditJob job={job} />}</JobLoader>;
}

function EditJob({ job }: { job: Job }) {
  const edit = useEditJob(job.id);
  return (
    <>
      <title>{`Edit ${job.title} | Cherryproof`}</title>
      <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">Edit {job.title}</h1>
      <JobFields
        initial={job}
        titleRequired
        submitLabel="Save changes"
        cancelTo={`/jobs/${job.id}`}
        save={(form) => edit.mutateAsync(form)}
      />
    </>
  );
}

interface JobFieldsProps {
  initial: JobForm;
  titleHint?: string;
  titleRequired?: boolean;
  submitLabel: string;
  cancelTo: string;
  save: (form: JobForm) => Promise<Job>;
}

function JobFields(props: JobFieldsProps) {
  const { initial, titleHint, titleRequired = false, submitLabel, cancelTo, save } = props;
  const navigate = useNavigate();
  const [failure, setFailure] = useState<string>();
  const { register, handleSubmit, setError, formState } = useForm<JobForm>({
    defaultValues: { title: initial.title, description: initial.description },
  });
  const { errors, isSubmitting, isDirty } = formState;

  const submit = handleSubmit(async (form) => {
    setFailure(undefined);
    try {
      const job = await save(form);
      await navigate(`/jobs/${job.id}`);
    } catch (error) {
      const fields = error instanceof ApiError ? Object.entries(error.fields) : [];
      for (const [name, message] of fields) setError(name as keyof JobForm, { message });
      const [first] = fields;
      if (first) document.getElementsByName(first[0])[0]?.focus();
      setFailure((error as Error).message);
    }
  });

  return (
    <form onSubmit={submit} noValidate className="sheet max-w-3xl space-y-6 p-5 sm:p-7">
      <LeaveGuard unsaved={isDirty && !isSubmitting} />
      <TextField
        label="Job title"
        hint={titleHint}
        error={errors.title?.message}
        {...register("title", {
          validate: (value) =>
            !titleRequired || Boolean(value.trim()) || "Enter a job title.",
        })}
      />
      <TextArea
        label="Job description"
        hint="Paste the whole text, including its headings"
        rows={16}
        error={errors.description?.message}
        {...register("description", {
          validate: (value) => Boolean(value.trim()) || "Paste the job description.",
          maxLength: {
            value: MAX_DESCRIPTION,
            message: `Shorten this to ${MAX_DESCRIPTION.toLocaleString("en")} characters.`,
          },
        })}
      />
      {failure && <Alert>{failure}</Alert>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={isSubmitting}>
          {submitLabel}
        </Button>
        <ButtonLink to={cancelTo} variant="outline">
          Cancel
        </ButtonLink>
      </div>
    </form>
  );
}
