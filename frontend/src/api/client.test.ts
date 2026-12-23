import { beforeEach, describe, expect, it, vi } from "vitest";
import { failure, fakeApi, session } from "@/test/fakeApi";

// A fresh copy per test, because the client keeps its token in module memory.
let api: typeof import("./client");
beforeEach(async () => {
  vi.resetModules();
  api = await import("./client");
});

describe("request", () => {
  it("renews an expired token once and retries with the new one", async () => {
    let attempts = 0;
    const calls = fakeApi({
      "POST /auth/login": () => session("old"),
      "POST /auth/refresh": () => session("new"),
      "GET /auth/me": () => (++attempts === 1 ? failure(401, "expired") : Response.json("ok")),
    });
    await api.login({ email: "a@b.co", password: "x" });
    expect(await api.request("GET", "/auth/me")).toBe("ok");
    expect(calls.filter((c) => c.endpoint === "GET /auth/me").map((c) => c.token)).toEqual([
      "Bearer old",
      "Bearer new",
    ]);
  });

  it("shares one refresh between simultaneous calls", async () => {
    let fresh = false;
    const calls = fakeApi({
      "GET /auth/me": () => (fresh ? Response.json("ok") : failure(401, "expired")),
      "POST /auth/refresh": () => {
        fresh = true;
        return session();
      },
    });
    await Promise.all([api.request("GET", "/auth/me"), api.request("GET", "/auth/me")]);
    expect(calls.filter((c) => c.endpoint === "POST /auth/refresh")).toHaveLength(1);
  });

  it("reports the end of the session when it cannot be renewed", async () => {
    fakeApi({
      "GET /auth/me": () => failure(401, "expired"),
      "POST /auth/refresh": () => failure(401, "ended"),
    });
    const ended = vi.fn();
    api.setSessionEndHandler(ended);
    await expect(api.request("GET", "/auth/me")).rejects.toMatchObject({ status: 401 });
    expect(ended).toHaveBeenCalledOnce();
  });

  it("does not end the session just because the network failed", async () => {
    fakeApi({
      "GET /auth/me": () => failure(401, "expired"),
      "POST /auth/refresh": () => Promise.reject(new TypeError("offline")),
    });
    const ended = vi.fn();
    api.setSessionEndHandler(ended);
    await expect(api.request("GET", "/auth/me")).rejects.toMatchObject({ status: 0 });
    expect(ended).not.toHaveBeenCalled();
  });

  it("explains a server error that is not JSON", async () => {
    fakeApi({ "GET /auth/me": () => new Response("<h1>Oops</h1>", { status: 500 }) });
    await expect(api.request("GET", "/auth/me")).rejects.toThrow("Something went wrong");
  });
});
