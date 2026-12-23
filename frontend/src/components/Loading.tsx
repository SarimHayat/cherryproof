import { LoaderCircle } from "lucide-react";
import { Alert } from "./Alert";
import { Button } from "./Button";

interface LoadingProps {
  what: string;
  /** For a list or a page: shows this many grey rows, so the content does not push things away. */
  rows?: number;
}

export function Loading({ what, rows }: LoadingProps) {
  if (rows) {
    return (
      <div role="status" className="sheet appear divide-line w-full divide-y overflow-hidden">
        <span className="sr-only">Loading {what}</span>
        {Array.from({ length: rows }, (_, row) => (
          <div key={row} aria-hidden className="space-y-2.5 px-5 py-4 motion-safe:animate-pulse">
            <div className="bg-raised h-4 w-2/5 rounded" />
            <div className="bg-raised h-3 w-3/5 rounded" />
          </div>
        ))}
      </div>
    );
  }
  return (
    <p role="status" className="text-muted flex items-center gap-3 py-8">
      <LoaderCircle aria-hidden className="text-action size-5 motion-safe:animate-spin" />
      Loading {what}
    </p>
  );
}

export function LoadFailed({ error, onRetry }: { error: Error; onRetry: () => void }) {
  return (
    <div className="max-w-xl space-y-4">
      <Alert>{error.message}</Alert>
      <Button variant="outline" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
