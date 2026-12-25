import { ChevronDown, LogOut, Menu, Moon, Search, Settings, Sun, X } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from "react-router";
import { useSession } from "@/features/auth/session";
import { chooseTheme, useIsDark } from "@/theme";
import { Alert } from "./Alert";
import { Announcer } from "./Announcer";
import { Avatar } from "./Avatar";
import { Button } from "./Button";
import { Logo } from "./Logo";

const pages = [
  { to: "/", label: "Dashboard" },
  // "also" are pages that belong to a part of the menu but have another address.
  { to: "/jobs", label: "Jobs", also: "/matches" },
  { to: "/candidates", label: "Candidates", also: "/compare" },
  { to: "/resumes", label: "Resumes" },
  { to: "/analytics", label: "Analytics" },
  { to: "/assistant", label: "Assistant" },
];

const round = "round-button bg-panel hover:bg-raised aria-[current=page]:bg-chosen aria-[current=page]:text-action";

function isIn(address: string, { to, also }: { to: string; also?: string }): boolean {
  if (to === "/") return address === to;
  return [to, also].some((start) => start && `${address}/`.startsWith(`${start}/`));
}

/** The window with the menu along the top. Every page is shown inside it. */
export function AppShell() {
  const { state } = useSession();
  const { pathname } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [failure, setFailure] = useState<string>();
  if (state.status !== "signed-in") return null;

  return (
    <div className="min-h-dvh lg:px-5 lg:pt-5 lg:pb-11 compact:px-3 compact:pt-2 compact:pb-[1.1rem]">
      <div className="window mx-auto flex min-h-dvh max-w-[108rem] flex-col lg:min-h-[calc(100dvh-4rem)] compact:min-h-[calc(100dvh-1.6rem)] fill:has-data-fill:h-[calc(100dvh-1.6rem)]">
        <header className="flex flex-wrap items-center gap-x-3 gap-y-3 max-[24rem]:gap-x-2 px-4 py-3 sm:px-6 lg:flex-nowrap lg:justify-between lg:px-8 lg:pt-6 lg:pb-2 compact:pt-2.5 compact:pb-0">
          <Link to="/" aria-label="Cherryproof" className="mr-auto rounded-lg lg:mr-0 xl:min-w-58">
            <Logo />
          </Link>
          <Button
            variant="quiet"
            className="bg-panel max-[24rem]:px-3 lg:hidden"
            aria-expanded={menuOpen}
            aria-controls="menu"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X aria-hidden className="size-5" /> : <Menu aria-hidden className="size-5" />}
            <span className="max-[24rem]:sr-only">Menu</span>
          </Button>
          <nav
            id="menu"
            aria-label="Main"
            className={`bg-panel gap-1 rounded-3xl p-1.5 max-lg:order-last max-lg:w-full max-lg:flex-col lg:flex lg:rounded-full compact:p-1 ${menuOpen ? "flex" : "max-lg:hidden"}`}
          >
            {pages.map((page) => (
              <Link
                key={page.to}
                to={page.to}
                aria-current={isIn(pathname, page) ? "page" : undefined}
                onClick={() => setMenuOpen(false)}
                className="hover:bg-raised aria-[current=page]:bg-action aria-[current=page]:text-on-action flex min-h-11 items-center rounded-full px-4 transition-colors aria-[current=page]:font-medium lg:px-3 xl:px-5 compact:pointer-fine:min-h-9.5"
              >
                {page.label}
              </Link>
            ))}
            <ThemeButton inMenu />
          </nav>
          <div className="flex items-center gap-2 lg:justify-end xl:min-w-58">
            <Link
              to="/candidates"
              state={{ search: true }}
              aria-label="Search candidates"
              title="Search candidates"
              className={`${round} max-sm:hidden`}
            >
              <Search aria-hidden className="size-5" />
            </Link>
            <ThemeButton />
            <Account onFailure={setFailure} />
          </div>
        </header>
        <main className="grow space-y-6 has-data-tall:flex has-data-tall:flex-col px-4 pt-4 pb-8 sm:px-6 lg:px-8 lg:pb-10 compact:space-y-3 compact:pt-3 compact:pb-6 compact:has-data-tall:pb-1 fill:has-data-fill:flex fill:has-data-fill:min-h-0 fill:has-data-fill:flex-col fill:has-data-fill:pb-2">
          {failure && <Alert>{failure}</Alert>}
          <Outlet />
        </main>
      </div>
      <Announcer />
      <ScrollRestoration />
    </div>
  );
}

/**
 * Light or dark in one press. "Same as my device" is in the settings.
 * The top of a phone has no room for it, so there it is the last row of the opened menu.
 */
function ThemeButton({ inMenu = false }: { inMenu?: boolean }) {
  const dark = useIsDark();
  const label = dark ? "Switch to light" : "Switch to dark";
  const Icon = dark ? Sun : Moon;
  return (
    <button
      type="button"
      aria-label={inMenu ? undefined : label}
      title={inMenu ? undefined : label}
      onClick={() => chooseTheme(dark ? "light" : "dark")}
      className={
        inMenu
          ? "hover:bg-raised flex min-h-11 items-center gap-3 rounded-full px-4 transition-colors sm:hidden"
          : `${round} max-sm:hidden`
      }
    >
      <Icon aria-hidden className="size-5" />
      {inMenu && label}
    </button>
  );
}

/** Who is signed in, the settings, and the way out. */
function Account({ onFailure }: { onFailure: (message?: string) => void }) {
  const { state, signOut } = useSession();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  if (state.status !== "signed-in") return null;
  const { full_name: name, email } = state.user;

  async function leave() {
    setBusy(true);
    onFailure(undefined);
    try {
      await signOut();
    } catch (error) {
      onFailure(`You are still signed in. ${(error as Error).message}`);
      setBusy(false);
      setOpen(false);
    }
  }

  return (
    <Dropdown
      open={open}
      onChange={setOpen}
      label="Your account"
      button={
        <>
          <Avatar name={name} />
          <ChevronDown
            aria-hidden
            className={`mr-2 size-4 transition-transform ${open ? "rotate-180" : ""}`}
          />
        </>
      }
    >
      <div className="px-2 pt-1">
        <p className="font-semibold wrap-anywhere">{name}</p>
        <p className="text-muted text-sm wrap-anywhere">{email}</p>
      </div>
      <div>
        <NavLink
          to="/settings"
          onClick={() => setOpen(false)}
          className="hover:bg-panel aria-[current=page]:bg-chosen aria-[current=page]:text-action tap flex items-center gap-3 rounded-xl px-2.5"
        >
          <Settings aria-hidden className="size-4.5" />
          Settings
        </NavLink>
        <button
          type="button"
          disabled={busy}
          aria-busy={busy || undefined}
          onClick={leave}
          className="hover:bg-panel tap flex w-full items-center gap-3 rounded-xl px-2.5 disabled:opacity-60"
        >
          <LogOut aria-hidden className="size-4.5" />
          Sign out
        </button>
      </div>
    </Dropdown>
  );
}

interface DropdownProps {
  open: boolean;
  onChange: (open: boolean) => void;
  label: string;
  button: ReactNode;
  children: ReactNode;
}

/** Opens under its button. Escape, a click elsewhere, or leaving it with Tab closes it. */
function Dropdown({ open, onChange, label, button, children }: DropdownProps) {
  const box = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const elsewhere = (event: Event) => {
      if (!box.current?.contains(event.target as Node)) onChange(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      onChange(false);
      opener.current?.focus();
    };
    document.addEventListener("pointerdown", elsewhere);
    document.addEventListener("focusin", elsewhere);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", elsewhere);
      document.removeEventListener("focusin", elsewhere);
      document.removeEventListener("keydown", escape);
    };
  }, [open, onChange]);
  return (
    <div ref={box} className="relative">
      <button
        ref={opener}
        type="button"
        aria-label={label}
        aria-expanded={open}
        onClick={() => onChange(!open)}
        className="bg-panel hover:bg-raised flex h-11 items-center gap-1.5 rounded-full p-0.5 transition-colors"
      >
        {button}
      </button>
      {open && (
        <div className="settle bg-canvas shadow-lifted absolute top-full right-0 z-30 mt-2 w-68 space-y-3 rounded-2xl p-3">
          {children}
        </div>
      )}
    </div>
  );
}
