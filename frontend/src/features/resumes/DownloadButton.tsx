import { useMutation } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Alert } from "@/components/Alert";
import { Button } from "@/components/Button";
import { downloadResume, type Resume } from "./api";

export function DownloadButton({ resume }: { resume: Resume }) {
  const download = useMutation({ mutationFn: () => downloadResume(resume) });
  return (
    <>
      <Button
        variant="outline"
        busy={download.isPending}
        onClick={() => download.mutate()}
        aria-label={`Download ${resume.original_filename}`}
      >
        {!download.isPending && <Download aria-hidden className="size-4 shrink-0" />}
        Download
      </Button>
      {download.isError && <Alert>{download.error.message}</Alert>}
    </>
  );
}
