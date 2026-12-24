import { Outlet } from "react-router";
import { Logo } from "@/components/Logo";

export function AuthLayout() {
  return (
    <div className="pieces flex min-h-dvh lg:px-5 lg:pt-5 lg:pb-11">
      <div className="window relative isolate mx-auto flex w-full max-w-[108rem] flex-col overflow-clip">
        <div aria-hidden className="pieces-ground" />
        <header className="px-5 pt-7 sm:px-10">
          <Logo />
        </header>
        <main className="m-auto w-full max-w-[32.5rem] px-5 pt-8 pb-14">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
