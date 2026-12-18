"use client";

import { LoaderCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { AuthResponse, User } from "@/lib/types";
import { AuthScreen } from "./auth-screen";
import { ServiceDesk } from "./service-desk";

export function AppShell() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = api.restoreToken();
    if (!token) {
      const timeoutId = window.setTimeout(() => setLoading(false), 0);
      return () => window.clearTimeout(timeoutId);
    }
    let active = true;
    void api.me()
      .then((profile) => { if (active) setUser(profile); })
      .catch(() => api.clearToken())
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  function authenticated(response: AuthResponse) {
    api.setToken(response.access_token);
    setUser(response.user);
  }

  const logout = useCallback(() => {
    api.clearToken();
    setUser(null);
  }, []);

  if (loading) {
    return <main className="session-loading"><LoaderCircle className="spin" size={26} /><span>Đang khôi phục phiên đăng nhập...</span></main>;
  }
  if (!user) return <AuthScreen onAuthenticated={authenticated} />;
  return <ServiceDesk user={user} onLogout={logout} />;
}
