import type { components } from "./schema";

export type User = components["schemas"]["UserResponse"];
export type Session = components["schemas"]["SessionResponse"];
export type LoginRequest = components["schemas"]["LoginRequest"];
export type RegisterRequest = components["schemas"]["RegisterRequest"];

export class ApiError extends Error {
  /** `status` is 0 when no usable answer came back. `fields` maps form fields to messages. */
  constructor(
    readonly status: number,
    message: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

const UNREACHABLE = "Can't reach TalentMatch. Check your connection and try again.";

// Kept in memory only. Code injected into the page could read localStorage at any time.
let accessToken: string | null = null;
let refreshing: Promise<Session> | null = null;
let onSessionEnd: () => void = () => {};

/** Called when the server says the session is over, for example after signing out elsewhere. */
export function setSessionEndHandler(handler: () => void) {
  onSessionEnd = handler;
}

async function toError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null);
  const detail: unknown = body?.detail;
  if (typeof detail === "string") return new ApiError(response.status, detail);
  if (Array.isArray(detail)) {
    const fields = Object.fromEntries(
      detail.map((item: { loc: unknown[]; msg: string }) => [String(item.loc.at(-1)), item.msg]),
    );
    return new ApiError(response.status, "Check the highlighted fields.", fields);
  }
  // The development proxy and most web servers answer 5xx when the API itself is down.
  return new ApiError(
    response.status >= 502 ? 0 : response.status,
    response.status >= 502 ? UNREACHABLE : "Something went wrong on the server. Try again.",
  );
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, UNREACHABLE);
  }
  if (!response.ok) throw await toError(response);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Call a protected endpoint. An expired access token is renewed once, then the call is retried. */
export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  try {
    return await send<T>(method, path, body);
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error;
  }
  try {
    await refreshSession();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) onSessionEnd();
    throw error;
  }
  return send<T>(method, path, body);
}

function keep(session: Session): Session {
  accessToken = session.access_token;
  return session;
}

/** Several calls can fail at the same moment; they all share one refresh. */
export function refreshSession(): Promise<Session> {
  refreshing ??= send<Session>("POST", "/auth/refresh")
    .then(keep)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export const login = (data: LoginRequest) => send<Session>("POST", "/auth/login", data).then(keep);

export const register = (data: RegisterRequest) =>
  send<Session>("POST", "/auth/register", data).then(keep);

export async function logout() {
  await send<void>("POST", "/auth/logout");
  accessToken = null;
}
