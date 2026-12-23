import { LoaderCircle } from "lucide-react";
import { Button } from "./Button";

interface FullPageMessageProps {
  title: string;
  busy?: boolean;
  action?: { label: string; onClick: () => void };
}

export function FullPageMessage({ title, busy, action }: FullPageMessageProps) {
  return (
    <main className="grid min-h-dvh place-content-center justify-items-center gap-5 p-6 text-center">
      {busy && <LoaderCircle aria-hidden className="text-job size-7 motion-safe:animate-spin" />}
      <p role="status" className="text-muted max-w-md text-lg">
        {title}
      </p>
      {action && <Button onClick={action.onClick}>{action.label}</Button>}
    </main>
  );
}
