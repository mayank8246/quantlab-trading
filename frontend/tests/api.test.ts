import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, errMsg } from "@/lib/api";

afterEach(() => vi.restoreAllMocks());
const res = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers: body === undefined ? {} : { "content-type": "application/json" } });

describe("api client", () => {
  it("returns parsed JSON and sends credentials same-origin", async () => {
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(res(200, { ok: 1 }));
    expect(await api("/x")).toEqual({ ok: 1 });
    expect(f.mock.calls[0][0]).toBe("/api/v1/x");
    expect((f.mock.calls[0][1] as RequestInit).credentials).toBe("same-origin");
  });
  it("returns null for 204", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));
    expect(await api("/x", { method: "DELETE" })).toBeNull();
  });
  it("throws ApiError carrying the server's code and message", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(res(422, { error: { code: "invalid_input", message: "Bad", details: [{ field: "email", message: "invalid" }] } }));
    const e = (await api("/x").catch((x: unknown) => x)) as ApiError;
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(422);
    expect(errMsg(e)).toBe("Bad: email invalid");
  });
  it("survives a non-JSON error body", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("boom", { status: 500 }));
    const e = (await api("/x").catch((x: unknown) => x)) as ApiError;
    expect(e.message).toContain("500");
  });
});
