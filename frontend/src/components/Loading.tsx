import { LoaderCircle } from "lucide-react";
import { Alert } from "./Alert";
import { Button } from "./Button";

export function Loading({ what }: { what: string }) {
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
