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

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const HEALTH_URL = process.env.NEXT_PUBLIC_HEALTH_URL ?? "http://localhost:8000/health";
const TOKEN_KEY = "nexadesk_access_token";
let accessToken: string | null = null;

async function request<T>(url: string, init?: RequestInit, authenticated = true): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(authenticated && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...init?.headers,
    },
    cache: "no-store",
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.detail ?? `API error ${response.status}`);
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
  approveCase: (id: string, approved: boolean) =>
    request<ServiceCase>(`${API_URL}/cases/${id}/approval`, {
      method: "POST",
      body: JSON.stringify({
        approved,
        note: approved ? "Approved from Service Desk console" : "Rejected from Service Desk console",
      }),
    }),
};
