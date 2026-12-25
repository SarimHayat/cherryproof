import { ButtonLink } from "@/components/ButtonLink";
import { FullPage } from "@/components/FullPage";

export function NotFoundPage() {
  return (
    <FullPage>
      <title>Page not found | Cherryproof</title>
      <h1 className="text-2xl font-semibold tracking-tight">Page not found</h1>
      <p className="text-muted">The address may be mistyped, or the page may have moved.</p>
      <ButtonLink to="/">Go to the dashboard</ButtonLink>
    </FullPage>
  );
}
