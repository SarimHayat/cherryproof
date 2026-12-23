import {
  BriefcaseBusiness,
  ChartColumn,
  FileUp,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, ScrollRestoration } from "react-router";
import { useSession } from "@/features/auth/session";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { Logo } from "./Logo";
import { ThemeChoice } from "./ThemeChoice";

// Only pages that exist. Each phase adds its own.
const pages = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/jobs", label: "Jobs", icon: BriefcaseBusiness },
  { to: "/candidates", label: "Candidates", icon: Users },
  { to: "/resumes", label: "Resumes", icon: FileUp },
  { to: "/analytics", label: "Analytics", icon: ChartColumn },
  { to: "/assistant", label: "Assistant", icon: MessageSquareText },
  { to: "/settings", label: "Settings", icon: Settings },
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
    <div className="min-h-dvh md:grid md:grid-cols-[14rem_minmax(0,1fr)]">
      <header className="bg-deep text-on-deep px-4 py-2 md:flex md:sticky md:top-0 md:h-dvh md:flex-col md:flex-nowrap md:items-stretch md:gap-5 md:overflow-y-auto md:px-3 md:py-5">
        <div className="flex items-center justify-between md:px-2.5">
          <Logo onDark />
          <Button
            variant="quiet"
            className="text-on-deep! enabled:hover:bg-deep-raised! -mr-2 md:hidden"
            aria-expanded={menuOpen}
            aria-controls="menu"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? (
              <X aria-hidden className="size-5" />
            ) : (
              <Menu aria-hidden className="size-5" />
            )}
            Menu
          </Button>
        </div>
        <div
          id="menu"
          className={`md:flex md:grow md:flex-col ${menuOpen ? "mt-3 max-md:block" : "max-md:hidden"}`}
        >
          <nav aria-label="Main" className="flex flex-col gap-0.5">
            {pages.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setMenuOpen(false)}
                className="text-deep-text hover:text-on-deep aria-[current=page]:bg-deep-raised aria-[current=page]:text-on-deep focus-visible:outline-spark tap flex items-center gap-3 rounded-lg px-2.5 transition-colors aria-[current=page]:font-semibold"
              >
                <Icon aria-hidden className="size-4.5 shrink-0" />
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="border-deep-raised flex min-w-0 flex-col gap-2 max-md:mt-3 max-md:border-t max-md:pt-3 md:mt-auto">
            <div className="min-w-0 px-2.5">
              <p className="truncate font-medium">{state.user.full_name}</p>
              <p className="text-deep-text truncate text-sm">{state.user.email}</p>
            </div>
            <ThemeChoice compact />
            <Button
              variant="quiet"
              busy={busy}
              onClick={leave}
              className="text-deep-text! enabled:hover:text-on-deep! enabled:hover:bg-deep-raised! focus-visible:outline-spark justify-start px-2.5!"
            >
              {!busy && <LogOut aria-hidden className="size-4.5" />}
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="w-full max-w-[112rem] space-y-6 px-4 py-5 md:px-8 md:py-6">
        {failure && <Alert>{failure}</Alert>}
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  );
}
