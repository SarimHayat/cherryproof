import { useEffect, useState } from "react";
import { useParams } from "react-router";
import { ApiError } from "@/api/client";
import { Button } from "@/components/Button";
import { ButtonLink } from "@/components/ButtonLink";
import { LoadFailed, Loading } from "@/components/Loading";
import { Section } from "@/components/Section";
import { type ResumeDetail, usePagePicture, useResume } from "@/features/resumes/api";
import { DownloadButton } from "@/features/resumes/DownloadButton";

/** The original document next to the text that was read from it. */
export function ResumePage() {
  const { id = "" } = useParams();
  const resume = useResume(id);
  if (resume.isPending) return <Loading what="the resume" />;
  if (resume.isError) {
    if (resume.error instanceof ApiError && [404, 422].includes(resume.error.status)) {
      return (
        <div className="space-y-4 compact:space-y-3">
          <title>Resume not found | Cherryproof</title>
          <h1 className="text-2xl font-semibold tracking-tight">Resume not found</h1>
          <p className="text-muted">This resume may have been deleted.</p>
          <ButtonLink to="/resumes" variant="outline">
            See your uploads
          </ButtonLink>
        </div>
      );
    }
    return <LoadFailed error={resume.error} onRetry={resume.refetch} />;
  }
  return <Preview resume={resume.data} />;
}

function Preview({ resume }: { resume: ResumeDetail }) {
  const isPdf = resume.content_type === "application/pdf";
  return (
    <>
      <title>{`${resume.original_filename} | Cherryproof`}</title>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h1 className="min-w-0 text-2xl font-semibold tracking-tight wrap-anywhere">
          {resume.original_filename}
        </h1>
        <div className="flex flex-wrap gap-3">
          {resume.candidate_id && (
            <ButtonLink to={`/candidates/${resume.candidate_id}`} variant="outline">
              See profile
            </ButtonLink>
          )}
          <DownloadButton resume={resume} />
        </div>
      </div>
      <div className={isPdf ? "grid items-start gap-6 lg:grid-cols-2" : ""}>
        {isPdf && (
          <div className="sheet min-w-0 p-5 sm:p-7 compact:px-4.5 compact:py-4">
            <Section title="Original">
              <PagePictures resume={resume} />
            </Section>
          </div>
        )}
        <div className="sheet min-w-0 p-5 sm:p-7 compact:px-4.5 compact:py-4">
          <Section
            title="Text that was read"
            empty={!resume.extracted_text && (resume.error_message ?? "No text has been read yet.")}
          >
            <p className="text-muted mb-4 max-w-prose">
              The profile is based on this text.
              {resume.used_ocr && " It comes from a scan, so letters and digits may be wrong."}
              {!isPdf && " Word files are shown as text only. Download the file to see its layout."}
            </p>
            <p className="max-w-prose whitespace-pre-wrap wrap-anywhere">{resume.extracted_text}</p>
          </Section>
        </div>
      </div>
    </>
  );
}

function PagePictures({ resume }: { resume: ResumeDetail }) {
  const [page, setPage] = useState(1);
  const pages = resume.page_count ?? 1;
  const picture = usePagePicture(resume.id, page);
  return (
    <div className="space-y-4 compact:space-y-3">
      {/* The space is reserved, so the page does not jump when the picture arrives. It is white
          like the paper in the picture, also in the dark. */}
      <div
        className={`border-line flex min-h-[60vh] flex-col justify-center overflow-hidden rounded-lg border ${picture.data ? "bg-white" : ""}`}
      >
        {picture.isPending && (
          <div className="p-6">
            <Loading what={`page ${page}`} />
          </div>
        )}
        {picture.isError && (
          <div className="p-6">
            <LoadFailed error={picture.error} onRetry={picture.refetch} />
          </div>
        )}
        {picture.data && (
          <Picture
            file={picture.data}
            alt={`Page ${page} of ${resume.original_filename}. Its text is in the section “Text that was read”.`}
          />
        )}
      </div>
      {pages > 1 && (
        <nav aria-label="Resume pages" className="flex items-center gap-4">
          <Button variant="outline" disabled={page === 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="tabular-nums">
            Page {page} of {pages}
          </span>
          <Button variant="outline" disabled={page === pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </div>
  );
}

function Picture({ file, alt }: { file: Blob; alt: string }) {
  const [address, setAddress] = useState<string>();
  useEffect(() => {
    const url = URL.createObjectURL(file);
    setAddress(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return address ? <img src={address} alt={alt} className="w-full" /> : null;
}
