import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { useSession } from "@/features/auth/session";
import { useCandidates } from "@/features/candidates/api";

export function DashboardPage() {
  const { state } = useSession();
  const candidates = useCandidates();
  if (state.status !== "signed-in") return null;
  return (
    <>
      <title>Dashboard | TalentMatch</title>
      <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere">
        Welcome, {state.user.full_name}
      </h1>
      {candidates.isPending && <Loading what="your workspace" />}
      {candidates.isError && <LoadFailed error={candidates.error} onRetry={candidates.refetch} />}
      {candidates.data?.total === 0 && (
        <section className="border-line max-w-2xl rounded-2xl border border-dashed p-8">
          <h2 className="text-xl font-semibold">Start with some resumes</h2>
          <p className="text-muted mt-2 mb-6">
            TalentMatch reads each one and builds a profile you can check and correct.
          </p>
          <ButtonLink to="/resumes">Upload resumes</ButtonLink>
        </section>
      )}
      {candidates.data && candidates.data.total > 0 && (
        <section className="border-line bg-panel max-w-2xl rounded-2xl border p-8">
          <h2 className="text-xl font-semibold">
            You have {candidates.data.total}{" "}
            {candidates.data.total === 1 ? "candidate" : "candidates"}
          </h2>
          <div className="mt-6 flex flex-wrap gap-3">
            <ButtonLink to="/candidates">See candidates</ButtonLink>
            <ButtonLink to="/resumes" variant="outline">
              Upload resumes
            </ButtonLink>
          </div>
        </section>
      )}
    </>
  );
}
