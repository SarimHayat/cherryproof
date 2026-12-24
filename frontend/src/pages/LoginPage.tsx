import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation } from "react-router";
import { ApiError, type LoginRequest } from "@/api/client";
import { Alert } from "@/components/Alert";
import { PieceButton } from "@/features/auth/PieceButton";
import { PieceField } from "@/features/auth/PieceField";
import { useSession } from "@/features/auth/session";

export function LoginPage() {
  const { state, signIn } = useSession();
  const location = useLocation();
  const [failure, setFailure] = useState<string>();
  const { register, handleSubmit, setError, formState } = useForm<LoginRequest>();
  const { errors, isSubmitting } = formState;

  const submit = handleSubmit(async (data) => {
    setFailure(undefined);
    try {
      await signIn(data);
    } catch (error) {
      if (error instanceof ApiError && error.fields.email) {
        setError("email", { message: "Enter a valid email address." }, { shouldFocus: true });
      } else {
        setFailure((error as Error).message);
      }
    }
  });

  return (
    <>
      <title>Sign in | Cherryproof</title>
      <div className="gap-x-6 sm:flex">
        <h1 className="w-(--name) shrink-0 text-5xl font-bold tracking-tight whitespace-nowrap sm:text-6xl">
          Sign in
        </h1>
        <p className="mt-3 text-lg font-semibold text-balance sm:mt-0 sm:max-w-80 sm:text-2xl">
          See why a candidate fits, not just a score
        </p>
      </div>
      {state.status === "signed-out" && state.notice && (
        <p role="status" className="mt-6 font-medium">
          {state.notice}
        </p>
      )}
      <form onSubmit={submit} noValidate className="mt-8 space-y-4 sm:mt-10">
        {failure && <Alert>{failure}</Alert>}
        <PieceField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register("email", { required: "Enter your email address." })}
        />
        <PieceField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register("password", { required: "Enter your password." })}
        />
        <PieceButton busy={isSubmitting}>
          Sign in
        </PieceButton>
      </form>
      <p className="text-muted mt-7 sm:pl-[calc(var(--name)+1.5rem)]">
        New to Cherryproof?{" "}
        <Link to="/register" state={location.state} className="text-action font-semibold underline">
          Create an account
        </Link>
      </p>
    </>
  );
}
