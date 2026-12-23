import { LayoutDashboard, LogOut } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router";
import { useSession } from "@/features/auth/session";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { Logo } from "./Logo";

// Only pages that exist. Each phase adds its own.
const pages = [{ to: "/", label: "Dashboard", icon: LayoutDashboard }];

export function AppShell() {
  const { state, signOut } = useSession();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string>();
  if (state.status !== "signed-in") return null;

  async function leave() {
    setBusy(true);
    setFailure(undefined);
    try {
      await signOut();
    } catch (error) {
      setFailure(`You are still signed in. ${(error as Error).message}`);
      setBusy(false);
    }
  }

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[15rem_1fr]">
      <header className="border-line bg-panel flex flex-wrap items-center gap-x-4 gap-y-2 border-b p-4 md:sticky md:top-0 md:h-dvh md:flex-col md:flex-nowrap md:items-stretch md:gap-6 md:border-r md:border-b-0 md:p-5">
        <Logo />
        <nav aria-label="Main" className="order-last w-full md:order-none">
          {pages.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end
              className="text-muted hover:text-ink aria-[current=page]:bg-raised aria-[current=page]:text-ink flex min-h-11 items-center gap-3 rounded-lg px-3 font-medium"
            >
              <Icon aria-hidden className="size-5" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex min-w-0 items-center gap-2 md:mt-auto md:ml-0 md:flex-col md:items-stretch">
          <div className="hidden min-w-0 px-3 md:block">
            <p className="truncate font-medium">{state.user.full_name}</p>
            <p className="text-muted truncate text-sm">{state.user.email}</p>
          </div>
          <Button variant="quiet" busy={busy} onClick={leave} className="md:justify-start md:px-3">
            {!busy && <LogOut aria-hidden className="size-5" />}
            Sign out
          </Button>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl space-y-6 p-6 md:p-10">
        {failure && <Alert>{failure}</Alert>}
        <Outlet />
      </main>
    </div>
  );
}
