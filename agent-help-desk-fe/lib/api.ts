import type {
  AuthConfig,
  AuthResponse,
  CaseCreate,
  CasePage,
  DashboardStats,
  Health,
  LoginInput,
  RegisterInput,
  ServiceCase,
  User,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/+$/, "");

/** Resolve a path on the API host (e.g. /docs); falls back to the bare path for relative API URLs. */
function apiHostUrl(path: string): string {
  try {
    return new URL(path, API_URL).toString();
  } catch {
    return path;
  }
}

const HEALTH_URL = `${API_URL}/health`;
export const DOCS_URL = process.env.NEXT_PUBLIC_DOCS_URL || apiHostUrl("/docs");
export const TOKEN_KEY = "nexadesk_access_token";
/** Requests that take longer than this are abandoned so the UI never hangs on a stuck backend. */
export const REQUEST_TIMEOUT_MS = 20_000;
/** Matches the backend's page size limit for GET /cases. */
export const CASE_PAGE_SIZE = 100;
let accessToken: string | null = null;

/** Error thrown for any failed API call; `status` is the HTTP status, or 0 when the backend could not be reached. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

export function isConflict(error: unknown): boolean {
  return error instanceof ApiError && error.status === 409;
}

type ValidationIssue = { loc?: (string | number)[]; msg?: string };

/** FastAPI returns `detail` as a string, or as a list of validation issues (422). */
export function describeError(detail: unknown, status: number): string {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((issue: ValidationIssue) => {
        const field = issue.loc?.filter((part) => part !== "body").join(".");
        return field ? `${field}: ${issue.msg ?? "không hợp lệ"}` : issue.msg ?? "Dữ liệu không hợp lệ";
      })
      .join("; ");
  }
  if (status === 429) return "Bạn thao tác quá nhanh. Vui lòng thử lại sau ít phút.";
  if (status >= 500) return `Backend gặp lỗi (${status}). Vui lòng thử lại sau.`;
  return `API error ${status}`;
}

async function send(url: string, init?: RequestInit, authenticated = true): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(authenticated && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        ...init?.headers,
      },
      cache: "no-store",
      signal: init?.signal ?? AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch (reason) {
    if (reason instanceof DOMException && reason.name === "TimeoutError") {
      throw new ApiError("Backend phản hồi quá chậm. Vui lòng thử lại.", 0);
    }
    throw new ApiError("Không kết nối được tới backend. Hãy kiểm tra API đang chạy.", 0);
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(describeError(payload?.detail, response.status), response.status);
  }
  return response;
}

async function request<T>(url: string, init?: RequestInit, authenticated = true): Promise<T> {
  const response = await send(url, init, authenticated);
  return response.json() as Promise<T>;
}

async function listCases(): Promise<CasePage> {
  const response = await send(`${API_URL}/cases?limit=${CASE_PAGE_SIZE}`);
  const items = (await response.json()) as ServiceCase[];
  const total = Number(response.headers.get("X-Total-Count"));
  return { items, total: Number.isFinite(total) && total >= items.length ? total : items.length };
}

export const api = {
  restoreToken: () => {
    accessToken = typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY);
    return accessToken;
  },
  setToken: (token: string) => {
    accessToken = token;
    window.localStorage.setItem(TOKEN_KEY, token);
  },
  clearToken: () => {
    accessToken = null;
    window.localStorage.removeItem(TOKEN_KEY);
  },
  /** Drop the in-memory token only, e.g. after another tab already removed it from storage. */
  forgetToken: () => {
    accessToken = null;
  },
  authConfig: () => request<AuthConfig>(`${API_URL}/auth/config`, undefined, false),
  register: (payload: RegisterInput) =>
    request<AuthResponse>(`${API_URL}/auth/register`, { method: "POST", body: JSON.stringify(payload) }, false),
  login: (payload: LoginInput) =>
    request<AuthResponse>(`${API_URL}/auth/login`, { method: "POST", body: JSON.stringify(payload) }, false),
  me: () => request<User>(`${API_URL}/auth/me`),
  health: () => request<Health>(HEALTH_URL, undefined, false),
  listCases,
  stats: () => request<DashboardStats>(`${API_URL}/stats`),
  createCase: (payload: CaseCreate) =>
    request<ServiceCase>(`${API_URL}/cases`, { method: "POST", body: JSON.stringify(payload) }),
  /** Records the decision; the case comes back as `processing` while the workflow resumes. */
  approveCase: (id: string, approved: boolean, note = "") =>
    request<ServiceCase>(`${API_URL}/cases/${encodeURIComponent(id)}/approval`, {
      method: "POST",
      body: JSON.stringify({
        approved,
        note: note.trim() || (approved ? "Approved from Service Desk console" : ""),
      }),
    }),
  retryCase: (id: string) =>
    request<ServiceCase>(`${API_URL}/cases/${encodeURIComponent(id)}/retry`, { method: "POST" }),
};
