import { afterEach, expect, it, vi } from "vitest";

import { DELETE, GET, POST } from "@/app/api/auth/[action]/route";

const origin = "https://lab.example.org";
const context = (action: string) => ({ params: Promise.resolve({ action }) });
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

it("uses the exact loopback browser origin after Next normalises the request URL", async () => {
  // #given a numeric loopback host with Next's localhost request URL
  vi.stubEnv("SITE_URL", "");
  const host = "127.0.0.1:18270";
  const upstream = vi.fn(async () => Response.json({ nonce: "abc", message: "sign", expires_at: 1800000000 }));
  vi.stubGlobal("fetch", upstream);
  // #when the browser signs in
  const result = await POST(new Request("http://localhost:18270/api/auth/nonce", {
    method: "POST", headers: { host, origin: `http://${host}` },
    body: JSON.stringify({ address: "1".repeat(32) }),
  }), context("nonce"));
  // #then the same exact origin is checked and relayed
  expect(result.status).toBe(200);
  expect(upstream).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({
    headers: expect.objectContaining({ get: expect.any(Function) }),
  }));
  const [, options] = vi.mocked(fetch).mock.calls[0]!;
  expect(new Headers(options?.headers).get("origin")).toBe(`http://${host}`);
});

it("uses the configured web origin behind the production reverse proxy", async () => {
  // #given a configured external site served by an internal Next listener
  vi.stubEnv("SITE_URL", origin);
  vi.stubGlobal("fetch", async () => Response.json({ address: null, expires_at: null }));
  // #when a same-site browser signs out
  const result = await DELETE(new Request("http://localhost:3000/api/auth/session", {
    method: "DELETE", headers: { origin },
  }), context("session"));
  // #then the matching external site can sign out successfully
  expect(result.status).toBe(200);
  expect(await result.json()).toEqual({ address: null, expires_at: null });
});

it("relays the verified HttpOnly session and keeps the response private", async () => {
  // #given
  const address = "1".repeat(32);
  const cookie = "sslab_session=example; HttpOnly; Secure; SameSite=Lax; Path=/";
  vi.stubGlobal("fetch", async () => Response.json({ address, expires_at: 1800000000 }, { headers: { "set-cookie": cookie } }));
  // #when
  const response = await POST(new Request(`${origin}/api/auth/verify`, {
    method: "POST", headers: { origin, "content-type": "application/json" },
    body: JSON.stringify({ address, signature: "example", message: "test" }),
  }), context("verify"));
  // #then
  expect(response.headers.get("set-cookie")).toBe(cookie);
  expect(response.headers.get("cache-control")).toContain("no-store");
});

it("refuses an unsupported operation or a cross-site logout before forwarding", async () => {
  // #given
  const upstream = vi.fn();
  vi.stubGlobal("fetch", upstream);
  // #when
  const read = await GET(new Request(origin), context("verify"));
  const write = await DELETE(new Request(origin, { method: "DELETE", headers: { origin: "https://other.example.org" } }), context("session"));
  // #then
  expect([read.status, write.status]).toEqual([404, 403]);
  expect(upstream).not.toHaveBeenCalled();
});
