import { Outlet } from "react-router";
import { Logo } from "@/components/Logo";

/** The window of the app, broken in two like the fields of the form in it. See styles/pieces.css. */
export function AuthLayout() {
  return (
    <div className="pieces min-h-dvh lg:px-5 lg:pt-5 lg:pb-11">
      <div className="pieces-window mx-auto max-w-[108rem]">
        <div aria-hidden className="half half-green">
          <div />
        </div>
        <div aria-hidden className="half half-paper">
          <div />
        </div>
        <header className="pieces-words">
          <Logo />
          <p className="max-w-80 text-3xl leading-[1.15] font-semibold tracking-tight text-balance lg:max-w-68 lg:text-4xl xl:max-w-100 xl:text-[2.875rem]">
            See why a candidate fits, not just a score
          </p>
        </header>
        <main className="pieces-form">
          <div className="mx-auto w-full max-w-[27rem]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
