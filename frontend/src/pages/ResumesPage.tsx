import { CircleAlert, CircleCheck, LoaderCircle } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { LoadFailed, Loading } from "@/components/Loading";
import {
  isWaiting,
  MAX_FILES,
  type Resume,
  useDeleteResume,
  useResumes,
  useRetryResume,
  useUpload,
} from "@/features/resumes/api";
import { DropZone } from "@/features/resumes/DropZone";

export function ResumesPage() {
  const upload = useUpload();
  const [tooMany, setTooMany] = useState(false);
  const problems = upload.data?.filter((result) => result.problem) ?? [];
  const accepted = (upload.data?.length ?? 0) - problems.length;

  function send(files: File[]) {
    setTooMany(files.length > MAX_FILES);
    if (files.length <= MAX_FILES) upload.mutate(files);
  }

  return (
    <>
      <title>Upload resumes | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Upload resumes</h1>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] compact:gap-3">
        <div className="space-y-4 compact:space-y-3">
          <DropZone busy={upload.isPending} onFiles={send} />
          {tooMany && <Alert>Choose at most {MAX_FILES} files at a time.</Alert>}
          {!tooMany && upload.isError && <Alert>{upload.error.message}</Alert>}
          {!tooMany && upload.isSuccess && (
            <div role="status" className="space-y-2">
              {accepted > 0 && (
                <p>
                  {accepted} {accepted === 1 ? "resume" : "resumes"} uploaded.
                </p>
              )}
              {problems.map(({ filename, problem }, index) => (
                <p key={index} className="text-danger wrap-anywhere">
                  {filename}: {problem?.message}
                </p>
              ))}
            </div>
          )}
        </div>
        <ResumeTable />
      </div>
    </>
  );
}

function ResumeTable() {
  const resumes = useResumes();
  if (resumes.isPending) return <Loading what="your uploads" rows={6} />;
  if (resumes.isError) return <LoadFailed error={resumes.error} onRetry={resumes.refetch} />;
  const { items, total } = resumes.data;
  if (total === 0) {
    return <p className="text-muted">Uploaded resumes appear here while they are being read.</p>;
  }
  return (
    <section aria-labelledby="uploads" className="sheet overflow-hidden">
      <h2 id="uploads" className="px-5 pt-5 pb-2 text-lg font-semibold">
        Your uploads
      </h2>
      <ul className="divide-line divide-y">
        {items.map((resume) => (
          <ResumeRow key={resume.id} resume={resume} />
        ))}
      </ul>
      {total > items.length && (
        <p className="text-muted border-line border-t px-5 py-3 text-sm">
          Showing the latest {items.length} of {total}.
        </p>
      )}
    </section>
  );
}

function ResumeRow({ resume }: { resume: Resume }) {
  const retry = useRetryResume();
  const remove = useDeleteResume();
  const [confirming, setConfirming] = useState(false);
  const failed = resume.status === "failed" || resume.status === "needs_ocr";
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3.5">
      <Status resume={resume} />
      <div className="min-w-0 flex-1 basis-56">
        <p className="font-medium wrap-anywhere">{resume.original_filename}</p>
        <p className={failed ? "text-danger" : isReady(resume) ? "sr-only" : "text-muted"}>
          {failed ? resume.error_message : describe(resume)}
        </p>
        {retry.isError && <p className="text-danger">{retry.error.message}</p>}
      </div>
      {resume.candidate_id && (
        <Link
          to={`/candidates/${resume.candidate_id}`}
          className="text-link inline-flex tap items-center font-semibold underline"
        >
          Open profile
        </Link>
      )}
      {failed && (
        <div className="flex gap-2">
          <Button
            variant="outline"
            busy={retry.isPending}
            onClick={() => retry.mutate(resume.id)}
            aria-label={`Try again: ${resume.original_filename}`}
          >
            Try again
          </Button>
          <Button
            variant="quiet"
            onClick={() => setConfirming(true)}
            aria-label={`Delete ${resume.original_filename}`}
          >
            Delete
          </Button>
        </div>
      )}
      {confirming && (
        <ConfirmDialog
          title={`Delete ${resume.original_filename}?`}
          confirmLabel="Delete resume"
          busy={remove.isPending}
          error={remove.error?.message}
          onConfirm={() => remove.mutate(resume.id)}
          onClose={() => setConfirming(false)}
        >
          <p>The uploaded file is removed permanently.</p>
        </ConfirmDialog>
      )}
    </li>
  );
}

function Status({ resume }: { resume: Resume }) {
  if (isWaiting(resume)) {
    return <LoaderCircle aria-hidden className="text-link size-5 motion-safe:animate-spin" />;
  }
  if (resume.status === "processed") {
    return <CircleCheck aria-hidden className="text-found size-5" />;
  }
  return <CircleAlert aria-hidden className="text-danger size-5" />;
}

/** The green tick already shows it, so the word is only there for a screen reader. */
function isReady(resume: Resume): boolean {
  return resume.status === "processed" && !resume.used_ocr;
}

function describe(resume: Resume): string {
  if (resume.status === "uploaded") return "Waiting to be read";
  if (resume.status === "processing") return "Reading";
  return resume.used_ocr ? "Read from a scan. Check the profile for mistakes." : "Ready";
}
