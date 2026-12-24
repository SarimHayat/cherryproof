import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <main className="grid min-h-dvh place-content-center gap-4 p-6 text-center">
      <title>Page not found | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Page not found</h1>
      <p className="text-muted">The address may be mistyped, or the page may have moved.</p>
      <Link to="/" className="text-action font-semibold underline">
        Go to the dashboard
      </Link>
    </main>
  );
}
