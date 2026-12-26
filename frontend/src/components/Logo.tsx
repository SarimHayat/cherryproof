import { Cherry } from "./Cherry";

export function Logo() {
  return (
    <span className="flex items-center gap-2 text-lg font-bold tracking-tight">
      <Cherry className="h-9" />
      Cherryproof
    </span>
  );
}
