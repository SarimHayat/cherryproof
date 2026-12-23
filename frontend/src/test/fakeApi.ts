import { vi } from "vitest";

export const ana = { id: "1", email: "ana@example.com", full_name: "Ana Silva" };

export const session = (token = "token-1") =>
  Response.json({ access_token: token, token_type: "bearer", expires_in: 900, user: ana });

export const failure = (status: number, detail: unknown) => Response.json({ detail }, { status });

type Handler = (init: RequestInit) => Response | Promise<Response>;

/** Replaces the network only. Everything above fetch runs for real. */
export function fakeApi(handlers: Record<string, Handler>) {
  const calls: { endpoint: string; body: unknown; token: string | undefined }[] = [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const endpoint = `${init.method} ${url.replace("/api/v1", "")}`;
    calls.push({
      endpoint,
      body: init.body ? JSON.parse(init.body as string) : undefined,
      token: (init.headers as Record<string, string>).Authorization,
    });
    const handler = handlers[endpoint];
    if (!handler) throw new Error(`Unexpected call: ${endpoint}`);
    return handler(init);
  });
  return calls;
}
