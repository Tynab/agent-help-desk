"use client";

import { LoaderCircle, RefreshCw, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, isUnauthorized, TOKEN_KEY } from "@/lib/api";
import type { AuthResponse, User } from "@/lib/types";
import { AuthScreen } from "./auth-screen";
import { ServiceDesk } from "./service-desk";

type SessionState =
  | { kind: "loading" }
  | { kind: "signed-out" }
  | { kind: "unreachable"; message: string }
  | { kind: "signed-in"; user: User };

export function AppShell() {
  const [session, setSession] = useState<SessionState>({ kind: "loading" });

  // Restore the saved session. Only a 401 means the token is bad; if the backend is just
  // down or restarting, keep the token and offer a retry instead of logging the user out.
  const restore = useCallback(async () => {
    const token = api.restoreToken();
    if (!token) {
      setSession({ kind: "signed-out" });
      return;
    }
    setSession({ kind: "loading" });
    try {
      setSession({ kind: "signed-in", user: await api.me() });
    } catch (reason) {
      if (isUnauthorized(reason)) {
        api.clearToken();
        setSession({ kind: "signed-out" });
      } else {
        setSession({ kind: "unreachable", message: reason instanceof Error ? reason.message : "Không kết nối được tới backend." });
      }
    }
  }, []);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => void restore(), 0);
    return () => window.clearTimeout(timeoutId);
  }, [restore]);

  // Keep tabs in step: signing out (or in) in one tab applies to the others.
  useEffect(() => {
    function onStorage(event: StorageEvent) {
      if (event.key !== TOKEN_KEY) return;
      if (event.newValue === null) {
        api.forgetToken();
        setSession({ kind: "signed-out" });
      } else {
        void restore();
      }
    }
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [restore]);

  function authenticated(response: AuthResponse) {
    api.setToken(response.access_token);
    setSession({ kind: "signed-in", user: response.user });
  }

  const logout = useCallback(() => {
    api.clearToken();
    setSession({ kind: "signed-out" });
  }, []);

  if (session.kind === "loading") {
    return (
      <main className="session-loading" aria-busy="true">
        <LoaderCircle className="spin" size={26} aria-hidden="true" />
        <span role="status">Đang khôi phục phiên đăng nhập...</span>
      </main>
    );
  }
  if (session.kind === "unreachable") {
    return (
      <main className="session-loading session-error" role="alert">
        <TriangleAlert size={26} aria-hidden="true" />
        <div>
          <strong>Chưa kết nối được tới backend.</strong>
          <p>{session.message} Phiên đăng nhập của bạn vẫn được giữ.</p>
          <div className="session-actions">
            <button type="button" onClick={() => void restore()}><RefreshCw size={15} aria-hidden="true" /> Thử lại</button>
            <button type="button" className="secondary" onClick={logout}>Đăng xuất</button>
          </div>
        </div>
      </main>
    );
  }
  if (session.kind === "signed-out") return <AuthScreen onAuthenticated={authenticated} />;
  return <ServiceDesk user={session.user} onLogout={logout} />;
}
