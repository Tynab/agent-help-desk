import type {
  AuthResponse,
  CaseCreate,
  DashboardStats,
  Health,
  LoginInput,
  RegisterInput,
  ServiceCase,
  User,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/+$/, "");

/** Resolve a path on the API host (e.g. /health, /docs); falls back to the bare path for relative API URLs. */
function apiHostUrl(path: string): string {
  try {
    return new URL(path, API_URL).toString();
  } catch {
    return path;
  }
}

const HEALTH_URL = process.env.NEXT_PUBLIC_HEALTH_URL ?? apiHostUrl("/health");
export const DOCS_URL = apiHostUrl("/docs");
const TOKEN_KEY = "nexadesk_access_token";
let accessToken: string | null = null;

/** Error thrown for any non-2xx API response; `status` lets callers react to 401 etc. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

type ValidationIssue = { loc?: (string | number)[]; msg?: string };

/** FastAPI returns `detail` as a string, or as a list of validation issues (422). */
function describeError(detail: unknown, status: number): string {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((issue: ValidationIssue) => {
        const field = issue.loc?.filter((part) => part !== "body").join(".");
        return field ? `${field}: ${issue.msg ?? "không hợp lệ"}` : issue.msg ?? "Dữ liệu không hợp lệ";
      })
      .join("; ");
  }
  return `API error ${status}`;
}

async function request<T>(url: string, init?: RequestInit, authenticated = true): Promise<T> {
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
    });
  } catch {
    throw new ApiError("Không kết nối được tới backend. Hãy kiểm tra API đang chạy.", 0);
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(describeError(payload?.detail, response.status), response.status);
  }
  return response.json() as Promise<T>;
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
  register: (payload: RegisterInput) =>
    request<AuthResponse>(`${API_URL}/auth/register`, { method: "POST", body: JSON.stringify(payload) }, false),
  login: (payload: LoginInput) =>
    request<AuthResponse>(`${API_URL}/auth/login`, { method: "POST", body: JSON.stringify(payload) }, false),
  me: () => request<User>(`${API_URL}/auth/me`),
  health: () => request<Health>(HEALTH_URL, undefined, false),
  listCases: () => request<ServiceCase[]>(`${API_URL}/cases`),
  stats: () => request<DashboardStats>(`${API_URL}/stats`),
  createCase: (payload: CaseCreate) =>
    request<ServiceCase>(`${API_URL}/cases`, { method: "POST", body: JSON.stringify(payload) }),
  approveCase: (id: string, approved: boolean, note?: string) =>
    request<ServiceCase>(`${API_URL}/cases/${encodeURIComponent(id)}/approval`, {
      method: "POST",
      body: JSON.stringify({
        approved,
        note: note?.trim() || (approved ? "Approved from Service Desk console" : "Rejected from Service Desk console"),
      }),
    }),
};
