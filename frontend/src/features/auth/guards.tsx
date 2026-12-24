import { Navigate, Outlet, useLocation } from "react-router";
import { FullPageMessage } from "@/components/FullPageMessage";
import { useSession } from "./session";

/** Wraps pages that need an account. The API checks again; this only avoids showing empty pages. */
export function RequireSession() {
  const { state, retry } = useSession();
  const location = useLocation();
  if (state.status === "loading") return <FullPageMessage title="Loading your workspace" busy />;
  if (state.status === "unreachable") {
    return <FullPageMessage title={state.message} action={{ label: "Try again", onClick: retry }} />;
  }
  if (state.status === "signed-out") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}

/** Wraps sign-in and registration, which make no sense when already signed in. */
export function RequireSignedOut() {
  const { state, retry } = useSession();
  const location = useLocation();
  if (state.status === "loading") return <FullPageMessage title="Loading Cherryproof" busy />;
  if (state.status === "unreachable") {
    return <FullPageMessage title={state.message} action={{ label: "Try again", onClick: retry }} />;
  }
  if (state.status === "signed-in") {
    const from: unknown = location.state?.from;
    return <Navigate to={typeof from === "string" ? from : "/"} replace />;
  }
  return <Outlet />;
}
