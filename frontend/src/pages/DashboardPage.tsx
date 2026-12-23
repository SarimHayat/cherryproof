import { useSession } from "@/features/auth/session";

export function DashboardPage() {
  const { state } = useSession();
  if (state.status !== "signed-in") return null;
  return (
    <>
      <title>Dashboard | TalentMatch</title>
      <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere">
        Welcome, {state.user.full_name}
      </h1>
      <section className="border-line max-w-2xl rounded-2xl border border-dashed p-8">
        <h2 className="text-xl font-semibold">Your workspace is empty</h2>
        <p className="text-muted mt-2">
          Your account is ready. Resume upload is being built next, and your candidates and jobs
          will appear here once you can add them.
        </p>
      </section>
    </>
  );
}
