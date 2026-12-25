import { Button } from "@/components/Button";

/** Shown when a page fails to load or to draw, for example after the connection was lost. */
export function BrokenPage() {
  return (
    <div className="space-y-4">
      <title>Something went wrong | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">This page could not be shown</h1>
      <p className="text-muted max-w-xl">
        Your data is safe. Check your connection, then reload the page.
      </p>
      <Button onClick={() => window.location.reload()}>Reload</Button>
    </div>
  );
}
