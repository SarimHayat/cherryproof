import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useCallback, useEffect, useMemo, useState } from "react";
import * as api from "@/api/client";
import { SessionContext, type SessionContextValue, type SessionState } from "./session";

export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<SessionState>({ status: "loading" });

  // A page reload loses the in-memory token, so ask the server whether the cookie is still valid.
  const restore = useCallback(async () => {
    try {
      const { user } = await api.refreshSession();
      setState({ status: "signed-in", user });
    } catch (error) {
      const signedOut = error instanceof api.ApiError && error.status === 401;
      setState(
        signedOut
          ? { status: "signed-out" }
          : { status: "unreachable", message: (error as Error).message },
      );
    }
  }, []);

  const end = useCallback(
    (notice?: string) => {
      // Remove cached data, so the next person on this computer cannot see it.
      queryClient.clear();
      setState({ status: "signed-out", notice });
    },
    [queryClient],
  );

  useEffect(() => {
    api.setSessionEndHandler(end);
    void restore();
  }, [end, restore]);

  const value = useMemo<SessionContextValue>(
    () => ({
      state,
      signIn: async (data) => {
        const { user } = await api.login(data);
        setState({ status: "signed-in", user });
      },
      signUp: async (data) => {
        const { user } = await api.register(data);
        setState({ status: "signed-in", user });
      },
      signOut: async () => {
        await api.logout();
        end();
      },
      rename: async (fullName) => {
        const user = await api.rename(fullName);
        setState({ status: "signed-in", user });
        return user.full_name;
      },
      deleteAccount: async (password) => {
        await api.deleteAccount(password);
        end("Your account and all its data are deleted.");
      },
      retry: () => {
        setState({ status: "loading" });
        void restore();
      },
    }),
    [state, end, restore],
  );

  return <SessionContext value={value}>{children}</SessionContext>;
}
