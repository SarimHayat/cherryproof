import { BriefcaseBusiness, CalendarDays, GraduationCap, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import { ApiError } from "@/api/client";
import { Avatar } from "@/components/Avatar";
import { Button } from "@/components/Button";
import { CheckingContext } from "@/components/checking";
import { ButtonLink } from "@/components/ButtonLink";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { CheckLabel, EvidenceNote, Quote } from "@/components/EvidenceNote";
import { Lines } from "@/components/Lines";
import { LoadFailed, Loading } from "@/components/Loading";
import { Section } from "@/components/Section";
import { StatTile, StatTiles } from "@/components/StatTile";
import { CandidateJobs } from "@/features/applications/CandidateJobs";
import { useCandidateJobs } from "@/features/applications/api";
import {
  type Candidate,
  useCandidate,
  useConfirmDetail,
  useDeleteCandidate,
} from "@/features/candidates/api";
import { formatMonths, formatPeriod } from "@/features/candidates/format";
import type { Resume } from "@/features/resumes/api";
import { DownloadButton } from "@/features/resumes/DownloadButton";

const CONTACT = [
  ["email", "Email"],
  ["phone", "Phone"],
  ["location", "Location"],
] as const;

export function CandidatePage() {
  const { id = "" } = useParams();
  const candidate = useCandidate(id);
  if (candidate.isPending) return <Loading what="the candidate" rows={6} />;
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
    <div className="space-y-4 compact:space-y-3">
      <title>Candidate not found | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Candidate not found</h1>
      <p className="text-muted">This candidate may have been deleted.</p>
      <ButtonLink to="/candidates" variant="outline">
        See all candidates
      </ButtonLink>
    </div>
  );
}

function Profile({ candidate }: { candidate: Candidate }) {
  const saved = Boolean(useLocation().state?.saved);
  const confirm = useConfirmDetail(candidate.id);
  const name = candidate.full_name ?? "Name not found";
  const contactLine = sharedLine(candidate);
  const scanned = candidate.resumes.some((resume) => resume.used_ocr);
  const worked =
    candidate.total_months === 0
      ? "Unknown"
      : `${candidate.total_is_approximate ? "About " : ""}${formatMonths(candidate.total_months)}`;
  return (
    <CheckingContext
      value={{ source: "resume", editTo: `/candidates/${candidate.id}/edit`, confirm }}
    >
      <title>{`${name} | Cherryproof`}</title>
      {saved && (
        <p role="status" className="text-found font-medium">
          Changes saved
        </p>
      )}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-center gap-4">
          <Avatar name={candidate.full_name} size="large" />
          <div className="min-w-0">
            <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{name}</h1>
            <EvidenceNote
              evidence={candidate.field_evidence.full_name}
              value={candidate.full_name}
              entry="full_name"
              what={name}
            />
            <p className="text-muted mt-1 wrap-anywhere">
              {candidate.work_experience[0]?.title ?? "No job title found"}
            </p>
          </div>
        </div>
        <div className="flex gap-3">
          <ButtonLink to="edit" variant="outline">
            Edit profile
          </ButtonLink>
          <DeleteCandidate id={candidate.id} name={name} />
        </div>
      </div>
      {scanned && (
        <p className="notice p-4">
          This resume was a scan, so letters and digits may have been misread. Check the contact
          details against the original file.
        </p>
      )}
      {candidate.same_email.length > 0 && (
        <p className="sheet p-4">
          {candidate.same_email.length === 1 ? "Another candidate has" : "Other candidates have"}{" "}
          the same email address:{" "}
          {candidate.same_email.map((other, index) => (
            <span key={other.id}>
              {index > 0 && ", "}
              <Link to={`/candidates/${other.id}`} className="text-action underline">
                {other.full_name ?? "Name not found"}
              </Link>
            </span>
          ))}
        </p>
      )}
      <StatTiles>
        <StatTile icon={CalendarDays} value={worked} label="Experience in total" />
        <StatTile
          icon={BriefcaseBusiness}
          value={candidate.work_experience.length}
          label={candidate.work_experience.length === 1 ? "Job in the resume" : "Jobs in the resume"}
        />
        <StatTile
          icon={GraduationCap}
          value={candidate.education.length}
          label={candidate.education.length === 1 ? "Education entry" : "Education entries"}
        />
        <StatTile
          icon={Sparkles}
          value={candidate.skills.length}
          label={candidate.skills.length === 1 ? "Skill found" : "Skills found"}
        />
      </StatTiles>
      <div className="grid items-start gap-4 lg:grid-cols-[5fr_3fr] compact:gap-3">
        <div className="min-w-0 space-y-4 compact:space-y-3">
          <CandidateJobs id={candidate.id} />
          <Section card title="Summary" empty={!candidate.summary && "No summary found."}>
            <Lines text={candidate.summary ?? ""} className="max-w-prose" />
          </Section>
          <Section
            card
            title="Work experience"
            empty={candidate.work_experience.length === 0 && "No jobs with dates were found."}
          >
            <ul className="space-y-7">
              {candidate.work_experience.map((job) => (
                <li key={job.id}>
                  <h3 className="font-semibold wrap-anywhere">{job.title ?? "Title not found"}</h3>
                  <p className="wrap-anywhere">{job.company ?? "Company not found"}</p>
                  <p className="text-muted">
                    {formatPeriod(job.start, job.end, job.is_current) ?? "Dates not found"}
                    {job.months != null && ` (${formatMonths(job.months)})`}
                  </p>
                  {job.description && (
                    <Lines text={job.description} className="mt-2 max-w-prose" />
                  )}
                  <EvidenceNote
                    evidence={job}
                    entry={job.id}
                    what={[job.title, job.company].filter(Boolean).join(", ")}
                  />
                </li>
              ))}
            </ul>
          </Section>
          <Section
            card
            title="Education"
            empty={candidate.education.length === 0 && "No education found."}
          >
            <ul className="space-y-5">
              {candidate.education.map((item) => (
                <li key={item.id}>
                  <h3 className="font-semibold wrap-anywhere">
                    {[item.degree ?? "Degree not found", item.field_of_study]
                      .filter(Boolean)
                      .join(", ")}
                  </h3>
                  <p className="wrap-anywhere">{item.institution ?? "Institution not found"}</p>
                  <p className="text-muted">{formatPeriod(item.start, item.end)}</p>
                  <EvidenceNote
                    evidence={item}
                    entry={item.id}
                    what={[item.degree, item.institution].filter(Boolean).join(", ")}
                  />
                </li>
              ))}
            </ul>
          </Section>
        </div>
        <div className="min-w-0 space-y-4 compact:space-y-3">
          <Section card title="Contact">
            <dl className="space-y-3">
              {CONTACT.map(([field, label]) => (
                <div key={field}>
                  <dt className="text-muted text-sm">{label}</dt>
                  <dd className="wrap-anywhere">
                    <p>{candidate[field] ?? "Not found"}</p>
                    <EvidenceNote
                      evidence={candidate.field_evidence[field]}
                      value={candidate[field]}
                      shownBelow={contactLine !== null}
                      entry={field}
                      what={candidate[field] ?? label}
                    />
                  </dd>
                </div>
              ))}
            </dl>
            {contactLine && <Quote>{contactLine}</Quote>}
          </Section>
          <Section card title="Skills" empty={candidate.skills.length === 0 && "No skills found."}>
            <ul className="space-y-5">
              {byLine(candidate.skills).map(([line, skills]) => (
                <li key={line}>
                  <ul className="flex flex-wrap gap-2">
                    {skills.map((skill) => (
                      <li
                        key={skill.id}
                        className="bg-panel rounded-full px-3 py-1 wrap-anywhere"
                      >
                        {skill.name}{" "}
                        <CheckLabel evidence={skill} entry={skill.id} what={skill.name} />
                      </li>
                    ))}
                  </ul>
                  {line && line !== skills[0]!.name && <Quote>{line}</Quote>}
                </li>
              ))}
            </ul>
          </Section>
          <Section card title="Resume">
            <ul className="space-y-2">
              {candidate.resumes.map((resume) => (
                <ResumeFile key={resume.id} resume={resume} />
              ))}
            </ul>
          </Section>
        </div>
      </div>
    </CheckingContext>
  );
}

/** Skills that come from the same line of the resume, so that the line is shown once. */
function byLine(skills: Candidate["skills"]) {
  const lines = new Map<string, Candidate["skills"]>();
  for (const skill of skills) {
    const line = skill.evidence ?? "";
    lines.set(line, [...(lines.get(line) ?? []), skill]);
  }
  return [...lines];
}

/** Resumes often have all contact details on one line. */
function sharedLine({ field_evidence }: Candidate): string | null {
  const lines = CONTACT.flatMap(([field]) => field_evidence[field]?.evidence ?? []);
  return lines.length > 1 && new Set(lines).size === 1 ? lines[0]! : null;
}

function ResumeFile({ resume }: { resume: Resume }) {
  return (
    <li className="space-y-2">
      <p className="wrap-anywhere">{resume.original_filename}</p>
      <div className="flex flex-wrap gap-3">
        <ButtonLink
          to={`/resumes/${resume.id}`}
          variant="outline"
          aria-label={`Preview ${resume.original_filename}`}
        >
          Preview
        </ButtonLink>
        <DownloadButton resume={resume} />
      </div>
    </li>
  );
}

function DeleteCandidate({ id, name }: { id: string; name: string }) {
  const [open, setOpen] = useState(false);
  const remove = useDeleteCandidate(id);
  const boards = useCandidateJobs(id).data?.filter((job) => job.stage) ?? [];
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
            This deletes their profile, uploaded files and scores, and what you decided about them.
          </p>
          {boards.length > 0 && (
            <p>
              They also leave the hiring board of {boards.map((job) => job.job_title).join(", ")},
              with their stage, interview date and notes.
            </p>
          )}
          <p>This cannot be undone.</p>
        </ConfirmDialog>
      )}
    </>
  );
}
