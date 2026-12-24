import { FileUp } from "lucide-react";
import { type DragEvent, useId, useState } from "react";
import { MAX_FILES } from "./api";

interface DropZoneProps {
  busy: boolean;
  onFiles: (files: File[]) => void;
}

export function DropZone({ busy, onFiles }: DropZoneProps) {
  const id = useId();
  const [over, setOver] = useState(false);

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    const files = [...event.dataTransfer.files];
    if (!busy && files.length > 0) onFiles(files);
  }

  return (
    <label
      htmlFor={id}
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`has-focus-visible:outline-action flex flex-col items-center gap-2 rounded-[1.25rem] border-2 border-dashed px-6 py-14 lg:min-h-80 lg:justify-center transition-colors text-center has-focus-visible:outline-2 has-focus-visible:outline-offset-2 ${over ? "border-action bg-chosen" : "border-control/60 bg-canvas"} ${busy ? "opacity-60" : "hover:border-action cursor-pointer"}`}
    >
      <FileUp aria-hidden className="text-action bg-chosen mb-1 size-14 rounded-full p-3.5" />
      <span className="text-lg font-semibold">
        {busy ? "Uploading" : "Choose resumes, or drop them here"}
      </span>
      <span className="text-muted">
        PDF or Word (.docx), up to 10 MB each and {MAX_FILES} at a time
      </span>
      <input
        id={id}
        type="file"
        multiple
        accept=".pdf,.docx"
        disabled={busy}
        className="sr-only"
        onChange={(event) => {
          const files = [...(event.target.files ?? [])];
          event.target.value = ""; // so choosing the same file again still works
          if (files.length > 0) onFiles(files);
        }}
      />
    </label>
  );
}
