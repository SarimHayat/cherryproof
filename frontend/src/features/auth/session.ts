import { createContext, use } from "react";
import type { LoginRequest, RegisterRequest, User } from "@/api/client";

export type SessionState =
  | { status: "loading" }
  | { status: "unreachable"; message: string }
  | { status: "signed-out" }
  | { status: "signed-in"; user: User };

export interface SessionContextValue {
  state: SessionState;
  signIn: (data: LoginRequest) => Promise<void>;
  signUp: (data: RegisterRequest) => Promise<void>;
  signOut: () => Promise<void>;
  retry: () => void;
}

export const SessionContext = createContext<SessionContextValue | null>(null);

export function useSession(): SessionContextValue {
  const value = use(SessionContext);
  if (!value) throw new Error("useSession must be used inside SessionProvider");
  return value;
}
