import {
  BriefcaseBusiness,
  ChartColumn,
  FileUp,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  SlidersHorizontal,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, ScrollRestoration } from "react-router";
import { useSession } from "@/features/auth/session";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { Logo } from "./Logo";

// Only pages that exist. Each phase adds its own.
const pages = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/jobs", label: "Jobs", icon: BriefcaseBusiness },
  { to: "/candidates", label: "Candidates", icon: Users },
  { to: "/resumes", label: "Resumes", icon: FileUp },
  { to: "/analytics", label: "Analytics", icon: ChartColumn },
  { to: "/assistant", label: "Assistant", icon: MessageSquareText },
  { to: "/settings/scoring", label: "Scoring weights", icon: SlidersHorizontal },
];

export function AppShell() {
  const { state, signOut } = useSession();
  const [busy, setBusy] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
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
      <header className="border-line bg-panel border-b p-4 md:flex md:sticky md:top-0 md:h-dvh md:flex-col md:flex-nowrap md:items-stretch md:gap-6 md:border-r md:border-b-0 md:p-5">
        <div className="flex items-center justify-between">
          <Logo />
          <Button
            variant="quiet"
            className="-mr-2 md:hidden"
            aria-expanded={menuOpen}
            aria-controls="menu"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X aria-hidden className="size-5" /> : <Menu aria-hidden className="size-5" />}
            Menu
          </Button>
        </div>
        <div
          id="menu"
          className={`md:flex md:grow md:flex-col ${menuOpen ? "mt-3 max-md:block" : "max-md:hidden"}`}
        >
          <nav aria-label="Main" className="flex flex-col gap-1">
            {pages.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setMenuOpen(false)}
                className="text-muted hover:text-ink aria-[current=page]:bg-raised aria-[current=page]:text-ink flex min-h-11 items-center gap-3 rounded-lg px-3 font-medium"
              >
                <Icon aria-hidden className="size-5 shrink-0" />
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="border-line flex min-w-0 flex-col gap-2 max-md:mt-3 max-md:border-t max-md:pt-3 md:mt-auto">
            <div className="min-w-0 px-3">
              <p className="truncate font-medium">{state.user.full_name}</p>
              <p className="text-muted truncate text-sm">{state.user.email}</p>
            </div>
            <Button variant="quiet" busy={busy} onClick={leave} className="justify-start px-3">
              {!busy && <LogOut aria-hidden className="size-5" />}
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl space-y-6 p-6 md:p-10">
        {failure && <Alert>{failure}</Alert>}
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  );
}
