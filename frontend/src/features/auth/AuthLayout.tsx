import { Outlet } from "react-router";
import { Logo } from "@/components/Logo";
import { EvidenceExample } from "./EvidenceExample";

export function AuthLayout() {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(26rem,5fr)_7fr]">
      <main className="bg-canvas flex flex-col px-6 py-8 sm:px-12">
        <Logo />
        <div className="my-auto w-full max-w-sm py-10">
          <Outlet />
        </div>
      </main>
      <aside className="bg-deep hidden flex-col justify-center gap-9 px-16 lg:flex">
        <h2 className="text-on-deep max-w-lg text-4xl leading-tight font-bold tracking-tight text-balance">
          See why a candidate fits, not just a score
        </h2>
        <EvidenceExample />
      </aside>
    </div>
  );
}
