import { Download } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import { ApiError } from "@/api/client";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { LoadFailed, Loading } from "@/components/Loading";
import { type Candidate, useCandidate, useDeleteCandidate } from "@/features/candidates/api";
import { EvidenceNote } from "@/features/candidates/EvidenceNote";
import { formatExperience, formatMonths, formatPeriod } from "@/features/candidates/format";
import { downloadResume, type Resume } from "@/features/resumes/api";

const CONTACT = [
  ["email", "Email"],
  ["phone", "Phone"],
  ["location", "Location"],
] as const;

export function CandidatePage() {
  const { id = "" } = useParams();
  const candidate = useCandidate(id);
  if (candidate.isPending) return <Loading what="the candidate" />;
  if (candidate.isError) {
    if (candidate.error instanceof ApiError && [404, 422].includes(candidate.error.status)) {
      return <CandidateMissing />;
    }
    return <LoadFailed error={candidate.error} onRetry={candidate.refetch} />;
  }
  return <Profile candidate={candidate.data} />;
}

export function CandidateMissing() {
  return (
    <div className="space-y-4">
      <title>Candidate not found | TalentMatch</title>
      <h1 className="text-3xl font-semibold tracking-tight">Candidate not found</h1>
      <p className="text-muted">This candidate may have been deleted.</p>
      <ButtonLink to="/candidates" variant="outline">
        See all candidates
      </ButtonLink>
    </div>
  );
}

function Profile({ candidate }: { candidate: Candidate }) {
  const saved = Boolean(useLocation().state?.saved);
  const name = candidate.full_name ?? "Name not found";
  const scanned = candidate.resumes.some((resume) => resume.used_ocr);
  return (
    <>
      <title>{`${name} | TalentMatch`}</title>
      {saved && (
        <p role="status" className="text-candidate font-medium">
          Changes saved
        </p>
      )}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-3xl font-semibold tracking-tight wrap-anywhere">{name}</h1>
          <EvidenceNote evidence={candidate.field_evidence.full_name} value={candidate.full_name} />
          <p className="text-muted mt-1">
            {formatExperience(candidate)}
          </p>
        </div>
        <div className="flex gap-3">
          <ButtonLink to="edit" variant="outline">
            Edit profile
          </ButtonLink>
          <DeleteCandidate id={candidate.id} name={name} />
        </div>
      </div>
      {scanned && (
        <p className="border-warning/50 text-warning rounded-lg border p-3">
          This resume was a scan, so letters and digits may have been misread. Check the contact
          details against the original file.
        </p>
      )}
      {candidate.same_email.length > 0 && (
        <p className="border-line rounded-lg border p-3">
          {candidate.same_email.length === 1 ? "Another candidate has" : "Other candidates have"} the same email address:{" "}
          {candidate.same_email.map((other, index) => (
            <span key={other.id}>
              {index > 0 && ", "}
              <Link to={`/candidates/${other.id}`} className="text-candidate underline">
                {other.full_name ?? "Name not found"}
              </Link>
            </span>
          ))}
        </p>
      )}
      <div className="grid gap-x-12 gap-y-10 lg:grid-cols-[5fr_3fr]">
        <div className="min-w-0 space-y-10">
          <Section title="Summary" empty={!candidate.summary && "No summary found."}>
            <p className="max-w-prose whitespace-pre-line wrap-anywhere">{candidate.summary}</p>
          </Section>
          <Section
            title="Work experience"
            empty={candidate.work_experience.length === 0 && "No jobs with dates were found."}
          >
            <ul className="space-y-7">
              {candidate.work_experience.map((job) => (
                <li key={job.id}>
                  <h3 className="text-lg font-semibold wrap-anywhere">
                    {job.title ?? "Title not found"}
                  </h3>
                  <p className="wrap-anywhere">{job.company ?? "Company not found"}</p>
                  <p className="text-muted">
                    {formatPeriod(job.start, job.end, job.is_current) ?? "Dates not found"}
                    {job.months != null && ` (${formatMonths(job.months)})`}
                  </p>
                  {job.description && (
                    <p className="mt-2 max-w-prose whitespace-pre-line wrap-anywhere">
                      {job.description}
                    </p>
                  )}
                  <EvidenceNote evidence={job} />
                </li>
              ))}
            </ul>
          </Section>
          <Section
            title="Education"
            empty={candidate.education.length === 0 && "No education found."}
          >
            <ul className="space-y-5">
              {candidate.education.map((item) => (
                <li key={item.id}>
                  <h3 className="text-lg font-semibold wrap-anywhere">
                    {[item.degree ?? "Degree not found", item.field_of_study]
                      .filter(Boolean)
                      .join(", ")}
                  </h3>
                  <p className="wrap-anywhere">{item.institution ?? "Institution not found"}</p>
                  <p className="text-muted">{formatPeriod(item.start, item.end)}</p>
                  <EvidenceNote evidence={item} />
                </li>
              ))}
            </ul>
          </Section>
        </div>
        <div className="min-w-0 space-y-10">
          <Section title="Contact">
            <dl className="space-y-4">
              {CONTACT.map(([field, label]) => (
                <div key={field}>
                  <dt className="text-muted text-sm">{label}</dt>
                  <dd className="wrap-anywhere">
                    <p>{candidate[field] ?? "Not found"}</p>
                    <EvidenceNote
                      evidence={candidate.field_evidence[field]}
                      value={candidate[field]}
                    />
                  </dd>
                </div>
              ))}
            </dl>
          </Section>
          <Section title="Skills" empty={candidate.skills.length === 0 && "No skills found."}>
            <ul className="space-y-4">
              {candidate.skills.map((skill) => (
                <li key={skill.id}>
                  <p className="font-medium wrap-anywhere">{skill.name}</p>
                  <EvidenceNote evidence={skill} value={skill.name} />
                </li>
              ))}
            </ul>
          </Section>
          <Section title="Original files">
            <ul className="space-y-2">
              {candidate.resumes.map((resume) => (
                <ResumeFile key={resume.id} resume={resume} />
              ))}
            </ul>
          </Section>
        </div>
      </div>
    </>
  );
}

interface SectionProps {
  title: string;
  empty?: string | false;
  children: ReactNode;
}

function Section({ title, empty, children }: SectionProps) {
  return (
    <section>
      <h2 className="border-line mb-4 border-b pb-2 text-xl font-semibold">{title}</h2>
      {empty ? <p className="text-muted">{empty}</p> : children}
    </section>
  );
}

function ResumeFile({ resume }: { resume: Resume }) {
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function download() {
    setBusy(true);
    setError(undefined);
    try {
      await downloadResume(resume);
    } catch (failure) {
      setError((failure as Error).message);
    }
    setBusy(false);
  }

  return (
    <li className="space-y-2">
      <Button variant="outline" busy={busy} onClick={download} className="max-w-full">
        {!busy && <Download aria-hidden className="size-4 shrink-0" />}
        <span className="truncate">Download {resume.original_filename}</span>
      </Button>
      {error && <Alert>{error}</Alert>}
    </li>
  );
}

function DeleteCandidate({ id, name }: { id: string; name: string }) {
  const [open, setOpen] = useState(false);
  const remove = useDeleteCandidate(id);
  const navigate = useNavigate();
  return (
    <>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Delete
      </Button>
      {open && (
        <ConfirmDialog
          title={`Delete ${name}?`}
          confirmLabel="Delete candidate"
          busy={remove.isPending}
          error={remove.error?.message}
          onConfirm={() => remove.mutate(undefined, { onSuccess: () => navigate("/candidates") })}
          onClose={() => setOpen(false)}
        >
          <p>
            Their profile and uploaded files are removed permanently. This cannot be undone.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
