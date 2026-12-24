import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation } from "react-router";
import { ApiError, type RegisterRequest } from "@/api/client";
import { Alert } from "@/components/Alert";
import { PieceButton } from "@/features/auth/PieceButton";
import { PieceField } from "@/features/auth/PieceField";
import { useSession } from "@/features/auth/session";

const FIELDS = ["full_name", "email", "password"] as const;

export function RegisterPage() {
  const { signUp } = useSession();
  const location = useLocation();
  const [failure, setFailure] = useState<string>();
  const { register, handleSubmit, setError, formState } = useForm<RegisterRequest>();
  const { errors, isSubmitting } = formState;

  const submit = handleSubmit(async (data) => {
    setFailure(undefined);
    try {
      await signUp(data);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setError("email", { message: error.message }, { shouldFocus: true });
        return;
      }
      const fields = error instanceof ApiError ? error.fields : {};
      const known = FIELDS.filter((field) => fields[field]);
      for (const field of known) setError(field, { message: fields[field] });
      if (known.length === 0) setFailure((error as Error).message);
    }
  });

  return (
    <>
      <title>Create an account | Cherryproof</title>
      <h1 className="text-4xl font-bold tracking-tight sm:text-6xl">Create an account</h1>
      <p className="mt-3 text-lg font-semibold text-balance sm:text-xl">
        See why a candidate fits, not just a score
      </p>
      <form onSubmit={submit} noValidate className="mt-8 space-y-4 sm:mt-10">
        {failure && <Alert>{failure}</Alert>}
        <PieceField
          label="Full name"
          autoComplete="name"
          error={errors.full_name?.message}
          {...register("full_name", {
            validate: (value) => value.trim() !== "" || "Enter your name.",
            maxLength: { value: 200, message: "Use 200 characters or fewer." },
          })}
        />
        <PieceField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register("email", {
            required: "Enter your email address.",
            pattern: { value: /^\s*\S+@\S+\.\S+\s*$/, message: "Enter a valid email address." },
          })}
        />
        <PieceField
          label="Password"
          type="password"
          autoComplete="new-password"
          hint="At least 12 characters. A few unrelated words work well."
          error={errors.password?.message}
          {...register("password", {
            required: "Choose a password.",
            minLength: { value: 12, message: "Use at least 12 characters." },
            maxLength: { value: 128, message: "Use 128 characters or fewer." },
          })}
        />
        <PieceButton busy={isSubmitting}>
          Create account
        </PieceButton>
      </form>
      <p className="text-muted mt-7 sm:pl-[calc(var(--name)+1.5rem)]">
        Already have an account?{" "}
        <Link to="/login" state={location.state} className="text-action font-semibold underline">
          Sign in
        </Link>
      </p>
    </>
  );
}
