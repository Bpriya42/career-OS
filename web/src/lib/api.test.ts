import { afterEach, describe, expect, it, vi } from "vitest";
import { errorCode, errorText, OFFLINE_MESSAGE } from "@shared/http";
import { ApiError, apiGet, apiSend } from "./api";

const reply = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status });

afterEach(() => vi.unstubAllGlobals());

async function fail(p: Promise<unknown>): Promise<ApiError> {
  try {
    await p;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error("expected the call to fail");
}

describe("api client", () => {
  it("returns undefined for 204", async () => {
    const f = vi.fn().mockResolvedValue(reply(204));
    vi.stubGlobal("fetch", f);
    await expect(apiSend("POST", "/signals/copy", { text: "x" })).resolves.toBeUndefined();
    const [path, init] = f.mock.calls[0]!;
    expect(path).toBe("/signals/copy");
    expect(init.method).toBe("POST");
    expect(init.credentials).toBe("same-origin");
    expect(init.headers["x-twin"]).toBe("1");
    expect(init.body).toBe(JSON.stringify({ text: "x" }));
  });

  it("returns the parsed body on 200", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply(200, { ok: true })));
    await expect(apiGet<{ ok: boolean }>("/health")).resolves.toEqual({ ok: true });
  });

  it("throws ApiError with the code on 409", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply(409, { detail: "Monthly cap $40.00 reached", code: "spend_cap" })));
    const e = await fail(apiSend("POST", "/jobs/1/contests", {}));
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(409);
    expect(e.code).toBe("spend_cap");
    expect(e.message).toBe("Monthly cap $40.00 reached");
    expect(errorCode(e)).toBe("spend_cap");
  });

  it("keeps code null when the body has none, and falls back to status: body", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply(500, { oops: 1 })));
    const e = await fail(apiGet("/x"));
    expect(e.code).toBeNull();
    expect(e.message).toBe('500: {"oops":1}');
  });

  it("turns a network failure into the offline message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const e = await fail(apiGet("/health"));
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(0);
    expect(e.message).toBe(OFFLINE_MESSAGE);
  });
});

describe("shared/http", () => {
  it("errorText reads detail from the status: body format", () => {
    expect(errorText(new Error('422: {"detail":"move not allowed"}'))).toBe("move not allowed");
    expect(errorText(new Error("plain"))).toBe("plain");
  });
  it("errorCode reads code from the status: body format", () => {
    expect(errorCode(new Error('409: {"detail":"x","code":"stale"}'))).toBe("stale");
    expect(errorCode(new Error('409: {"detail":"x"}'))).toBeNull();
    expect(errorCode(new Error('409: {"code":"made_up"}'))).toBeNull();
    expect(errorCode(new Error("offline"))).toBeNull();
  });
});
