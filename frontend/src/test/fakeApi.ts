import { vi } from "vitest";

export const ana = { id: "1", email: "ana@example.com", full_name: "Ana Silva" };

export const session = (token = "token-1") =>
  Response.json({ access_token: token, token_type: "bearer", expires_in: 900, user: ana });

export const failure = (status: number, detail: unknown) => Response.json({ detail }, { status });

type Handler = (init: RequestInit, query: URLSearchParams) => Response | Promise<Response>;

/** Replaces the network only. Everything above fetch runs for real. */
export function fakeApi(handlers: Record<string, Handler>) {
  const calls: { endpoint: string; query: string; body: unknown; token: string | undefined }[] =
    [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const [path = "", query = ""] = url.replace("/api/v1", "").split("?");
    const endpoint = `${init.method} ${path}`;
    calls.push({
      endpoint,
      query,
      body: typeof init.body === "string" ? JSON.parse(init.body) : init.body,
      token: (init.headers as Record<string, string>).Authorization,
    });
    const handler = handlers[endpoint];
    if (!handler) throw new Error(`Unexpected call: ${endpoint}`);
    return handler(init, new URLSearchParams(query));
  });
  return calls;
}

export const quiet = () => Response.json({ people: [] });

export const emptyList = () => Response.json({ items: [], total: 0 });
