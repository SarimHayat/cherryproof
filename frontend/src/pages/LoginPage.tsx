import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation } from "react-router";
import { ApiError, type LoginRequest } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { TextField } from "@/components/TextField";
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
      <title>Sign in | TalentMatch</title>
      <h1 className="text-3xl font-semibold tracking-tight">Sign in</h1>
      {state.status === "signed-out" && state.notice && (
        <p role="status" className="text-job mt-4 font-medium">
          {state.notice}
        </p>
      )}
      <form onSubmit={submit} noValidate className="mt-8 space-y-5">
        {failure && <Alert>{failure}</Alert>}
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register("email", { required: "Enter your email address." })}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register("password", { required: "Enter your password." })}
        />
        <Button type="submit" busy={isSubmitting} className="w-full">
          Sign in
        </Button>
      </form>
      <p className="text-muted mt-6">
        New to TalentMatch?{" "}
        <Link to="/register" state={location.state} className="text-job font-semibold underline">
          Create an account
        </Link>
      </p>
    </>
  );
}
