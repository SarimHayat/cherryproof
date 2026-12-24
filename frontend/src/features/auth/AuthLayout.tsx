import { Outlet } from "react-router";
import { Logo } from "@/components/Logo";

export function AuthLayout() {
  return (
    <div className="pieces relative isolate flex min-h-dvh flex-col overflow-x-clip">
      <div aria-hidden className="pieces-ground" />
      <header className="px-5 pt-7 sm:px-12 sm:pt-10">
        <Logo />
      </header>
      <main className="m-auto w-full max-w-[32.5rem] px-5 pt-8 pb-14">
        <Outlet />
      </main>
    </div>
  );
}
