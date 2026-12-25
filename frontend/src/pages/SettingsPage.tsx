import { useState } from "react";
import { useForm } from "react-hook-form";
import * as api from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { Dialog } from "@/components/Dialog";
import { Section } from "@/components/Section";
import { TextField } from "@/components/TextField";
import { ThemeChoice } from "@/components/ThemeChoice";
import { useSession } from "@/features/auth/session";

export function SettingsPage() {
  return (
    <>
      <title>Settings | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
      <div className="grid items-start gap-4 lg:grid-cols-2 compact:gap-3">
        <div className="space-y-4 compact:space-y-3">
          <Section card title="Your name">
            <NameForm />
          </Section>
          <Section card title="Appearance">
            <ThemeChoice />
          </Section>
          <Section card title="Scoring">
            <p className="text-muted mb-4">
              Decide how much skills, meaning and experience count in every score.
            </p>
            <ButtonLink to="/settings/scoring" variant="outline">
              Change scoring weights
            </ButtonLink>
          </Section>
          <Section card title="Messages">
            <p className="text-muted mb-4">
              The texts that are ready when you write to a candidate, such as an invitation.
            </p>
            <ButtonLink to="/settings/messages" variant="outline">
              Change your messages
            </ButtonLink>
          </Section>
        </div>
        <div className="space-y-4 compact:space-y-3">
          <Section card title="Password">
            <PasswordForm />
          </Section>
          <Section card title="Delete account">
            <DeleteAccount />
          </Section>
        </div>
      </div>
    </>
  );
}

function Saved({ children }: { children: string }) {
  return (
    <p role="status" className="text-found font-medium">
      {children}
    </p>
  );
}

function NameForm() {
  const { state, rename } = useSession();
  const [saved, setSaved] = useState(false);
  const [failure, setFailure] = useState<string>();
  const { register, handleSubmit, reset, formState } = useForm({
    defaultValues: { full_name: state.status === "signed-in" ? state.user.full_name : "" },
  });

  const submit = handleSubmit(async ({ full_name }) => {
    setFailure(undefined);
    try {
      reset({ full_name: await rename(full_name) });
      setSaved(true);
    } catch (error) {
      setFailure((error as Error).message);
    }
  });

  return (
    <form onSubmit={submit} onChange={() => setSaved(false)} noValidate className="space-y-5">
      <TextField
        label="Full name"
        autoComplete="name"
        error={formState.errors.full_name?.message}
        {...register("full_name", {
          validate: (value) => value.trim() !== "" || "Enter your name.",
          maxLength: { value: 200, message: "Use 200 characters or fewer." },
        })}
      />
      {failure && <Alert>{failure}</Alert>}
      {saved && <Saved>Name saved.</Saved>}
      <Button type="submit" busy={formState.isSubmitting}>
        Save name
      </Button>
    </form>
  );
}

function PasswordForm() {
  const [saved, setSaved] = useState(false);
  const [failure, setFailure] = useState<string>();
  const { register, handleSubmit, reset, setError, formState } = useForm({
    defaultValues: { current_password: "", new_password: "" },
  });
  const { errors, isSubmitting } = formState;

  const submit = handleSubmit(async (data) => {
    setFailure(undefined);
    try {
      await api.changePassword(data);
      reset();
      setSaved(true);
    } catch (error) {
      const { message } = error as Error;
      if (error instanceof api.ApiError && error.status === 403) {
        setError("current_password", { message }, { shouldFocus: true });
      } else {
        setFailure(message);
      }
    }
  });

  return (
    <form onSubmit={submit} onChange={() => setSaved(false)} noValidate className="space-y-5">
      <TextField
        label="Current password"
        type="password"
        autoComplete="current-password"
        error={errors.current_password?.message}
        {...register("current_password", { required: "Enter your current password." })}
      />
      <TextField
        label="New password"
        type="password"
        autoComplete="new-password"
        hint="At least 12 characters. You will be signed out on all other devices."
        error={errors.new_password?.message}
        {...register("new_password", {
          required: "Choose a new password.",
          minLength: { value: 12, message: "Use at least 12 characters." },
          maxLength: { value: 128, message: "Use 128 characters or fewer." },
        })}
      />
      {failure && <Alert>{failure}</Alert>}
      {saved && <Saved>Password changed. Other devices are signed out.</Saved>}
      <Button type="submit" busy={isSubmitting}>
        Change password
      </Button>
    </form>
  );
}

function DeleteAccount() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p className="text-muted mb-4">
        This removes your account with every job, candidate, score and uploaded resume. It cannot be
        undone.
      </p>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Delete account
      </Button>
      {open && <DeleteDialog onClose={() => setOpen(false)} />}
    </>
  );
}

function DeleteDialog({ onClose }: { onClose: () => void }) {
  const { deleteAccount } = useSession();
  const [failure, setFailure] = useState<string>();
  const { register, handleSubmit, setError, formState } = useForm({
    defaultValues: { password: "" },
  });
  const { errors, isSubmitting } = formState;

  const submit = handleSubmit(async ({ password }) => {
    setFailure(undefined);
    try {
      await deleteAccount(password);
    } catch (error) {
      const { message } = error as Error;
      if (error instanceof api.ApiError && error.status === 403) {
        setError("password", { message }, { shouldFocus: true });
      } else {
        setFailure(message);
      }
    }
  });

  return (
    <Dialog title="Delete your account?" busy={isSubmitting} onClose={onClose}>
      <form onSubmit={submit} noValidate className="mt-2 space-y-5">
        <p className="text-muted">
          All your jobs, candidates, scores and uploaded resumes are deleted for good. Enter your
          password to confirm.
        </p>
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register("password", { required: "Enter your password." })}
        />
        {failure && <Alert>{failure}</Alert>}
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="quiet" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" busy={isSubmitting}>
            Delete everything
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
