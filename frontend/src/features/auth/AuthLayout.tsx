import { Outlet, useLocation } from "react-router";
import { Logo } from "@/components/Logo";

export function AuthLayout() {
  // Two fields leave room for larger pieces than three do.
  const roomy = useLocation().pathname === "/login";
  return (
    <div
      className={`pieces ${roomy ? "pieces-roomy" : ""} relative isolate flex min-h-dvh flex-col overflow-x-clip`}
    >
      <div aria-hidden className="pieces-ground" />
      <header className="px-5 pt-7 sm:px-12 sm:pt-10">
        <Logo />
      </header>
      <main className="m-auto w-full max-w-[51.25rem] px-5 pt-8 pb-14">
        <Outlet />
      </main>
    </div>
  );
}
