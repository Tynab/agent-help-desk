// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, describeError, isConflict, isUnauthorized } from "./api";

function jsonResponse(body: unknown, init: ResponseInit = {}) {
  return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" }, ...init });
}

afterEach(() => vi.unstubAllGlobals());

describe("describeError", () => {
  it("uses a string detail as is", () => {
    expect(describeError("Case not found", 404)).toBe("Case not found");
  });

  it("joins FastAPI validation issues with their field names", () => {
    const detail = [{ loc: ["body", "request"], msg: "too short" }, { loc: ["body"], msg: "bad body" }];
    expect(describeError(detail, 422)).toBe("request: too short; bad body");
  });

  it("explains rate limits and server errors in plain words", () => {
    expect(describeError(null, 429)).toMatch(/quá nhanh/);
    expect(describeError(undefined, 503)).toMatch(/503/);
    expect(describeError(undefined, 418)).toBe("API error 418");
  });
});

describe("api", () => {
  it("reads the total from X-Total-Count when listing cases", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse([{ id: "a" }], { headers: { "X-Total-Count": "250" } }));
    vi.stubGlobal("fetch", fetchMock);
    const page = await api.listCases();
    expect(page.total).toBe(250);
    expect(page.items).toHaveLength(1);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/cases\?limit=100$/);
  });

  it("falls back to the page size when the total header is missing", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse([{ id: "a" }, { id: "b" }])));
    expect((await api.listCases()).total).toBe(2);
  });

  it("sends the reviewer's note with a rejection, and a default note with an approval", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(jsonResponse({})));
    vi.stubGlobal("fetch", fetchMock);
    await api.approveCase("case/1", false, "  Thiếu xác minh  ");
    await api.approveCase("case-2", true);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/cases\/case%2F1\/approval$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ approved: false, note: "Thiếu xác minh" });
    expect(JSON.parse(fetchMock.mock.calls[1][1].body).note).toMatch(/Approved/);
  });

  it("turns HTTP errors into ApiError with the status", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: "Already decided" }, { status: 409 })));
    const error = await api.retryCase("x").catch((reason: unknown) => reason);
    expect(error).toBeInstanceOf(ApiError);
    expect(isConflict(error)).toBe(true);
    expect(isUnauthorized(error)).toBe(false);
    expect((error as ApiError).message).toBe("Already decided");
  });

  it("reports an unreachable or slow backend with status 0", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    await expect(api.me()).rejects.toMatchObject({ status: 0, message: expect.stringMatching(/Không kết nối/) });
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new DOMException("timed out", "TimeoutError")));
    await expect(api.me()).rejects.toMatchObject({ status: 0, message: expect.stringMatching(/quá chậm/) });
  });

  it("sends the bearer token only on authenticated calls", async () => {
    const storage = new Map<string, string>();
    vi.stubGlobal("window", { localStorage: { getItem: (k: string) => storage.get(k) ?? null, setItem: (k: string, v: string) => storage.set(k, v), removeItem: (k: string) => storage.delete(k) } });
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(jsonResponse({ allow_registration: true })));
    vi.stubGlobal("fetch", fetchMock);
    api.setToken("token-123");
    await api.me();
    await api.authConfig();
    api.clearToken();
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer token-123");
    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBeUndefined();
    expect(storage.size).toBe(0);
  });
});
