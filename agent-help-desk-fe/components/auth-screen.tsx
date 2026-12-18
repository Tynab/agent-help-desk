"use client";

import { ArrowRight, Bot, CheckCircle2, LoaderCircle, LockKeyhole, ShieldCheck, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { AuthResponse, LoginInput, RegisterInput } from "@/lib/types";

type Mode = "login" | "register";

// Only local demo builds set NEXT_PUBLIC_SHOW_DEMO_ACCOUNT=true; real deployments never show it.
const SHOW_DEMO_ACCOUNT = process.env.NEXT_PUBLIC_SHOW_DEMO_ACCOUNT === "true";

const registerInitial: RegisterInput = {
  email: "",
  employee_id: "",
  full_name: "",
  department: "",
  password: "",
};

export function AuthScreen({ onAuthenticated }: { onAuthenticated: (response: AuthResponse) => void }) {
  const [mode, setMode] = useState<Mode>("login");
  const [login, setLogin] = useState<LoginInput>({ email: "", password: "" });
  const [register, setRegister] = useState(registerInitial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [allowRegistration, setAllowRegistration] = useState(true);

  // Hide the sign-up tab when the backend has self-registration turned off.
  useEffect(() => {
    let active = true;
    api.authConfig()
      .then((config) => {
        if (!active) return;
        setAllowRegistration(config.allow_registration);
        if (!config.allow_registration) setMode("login");
      })
      .catch(() => { /* Keep the default; the backend still enforces the setting. */ });
    return () => { active = false; };
  }, []);

  function switchMode(next: Mode) {
    setMode(next);
    setError("");
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const response = mode === "login" ? await api.login(login) : await api.register(register);
      onAuthenticated(response);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể xác thực");
    } finally { setBusy(false); }
  }

  const registering = mode === "register" && allowRegistration;

  return (
    <main className="auth-shell">
      <section className="auth-story">
        <div className="auth-brand"><span><Sparkles size={23} aria-hidden="true" /></span><strong>NexaDesk</strong></div>
        <div className="auth-copy">
          <span className="auth-kicker"><ShieldCheck size={16} aria-hidden="true" /> CONTROLLED AI OPERATIONS</span>
          <h1>Service Desk thông minh.<br />Mọi hành động đều<br /><em>có trách nhiệm.</em></h1>
          <p>LangGraph điều phối từng bước, PostgreSQL lưu toàn bộ state và con người giữ quyền quyết định ở các hành động rủi ro cao.</p>
          <div className="auth-features">
            <span><CheckCircle2 size={15} aria-hidden="true" /> Stateful workflow</span>
            <span><CheckCircle2 size={15} aria-hidden="true" /> Role-based approval</span>
            <span><CheckCircle2 size={15} aria-hidden="true" /> Persistent audit trail</span>
          </div>
        </div>
        <div className="auth-tech"><Bot size={16} aria-hidden="true" /> FastAPI · LangGraph · OpenAI · PostgreSQL</div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <span className="auth-icon"><LockKeyhole size={22} aria-hidden="true" /></span>
          <h2>{registering ? "Tạo tài khoản nhân viên" : "Chào mừng trở lại"}</h2>
          <p>{registering ? "Hồ sơ sẽ được dùng làm danh tính cho mọi service request." : "Đăng nhập để truy cập Service Operations Console."}</p>
          {allowRegistration && (
            <div className="auth-tabs" role="tablist" aria-label="Chọn cách vào hệ thống">
              <button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "active" : ""} onClick={() => switchMode("login")}>Đăng nhập</button>
              <button type="button" role="tab" aria-selected={mode === "register"} className={mode === "register" ? "active" : ""} onClick={() => switchMode("register")}>Đăng ký</button>
            </div>
          )}
          <form onSubmit={submit} className="auth-form" aria-describedby={error ? "auth-error" : undefined}>
            {registering && (
              <>
                <label><span>Họ và tên</span><input required minLength={2} maxLength={120} autoComplete="name" value={register.full_name} onChange={(e) => setRegister({ ...register, full_name: e.target.value })} placeholder="Nguyễn Minh An" /></label>
                <div className="auth-two">
                  <label><span>Mã nhân viên</span><input required minLength={2} maxLength={50} value={register.employee_id} onChange={(e) => setRegister({ ...register, employee_id: e.target.value })} placeholder="EMP-1024" /></label>
                  <label><span>Phòng ban</span><input required minLength={2} maxLength={100} autoComplete="organization-title" value={register.department} onChange={(e) => setRegister({ ...register, department: e.target.value })} placeholder="Sales" /></label>
                </div>
              </>
            )}
            <label><span>Email doanh nghiệp</span><input type="email" required maxLength={255} autoComplete="email" value={registering ? register.email : login.email} onChange={(e) => registering ? setRegister({ ...register, email: e.target.value }) : setLogin({ ...login, email: e.target.value })} placeholder="name@company.com" /></label>
            <label><span>Mật khẩu</span><input type="password" required minLength={8} maxLength={72} autoComplete={registering ? "new-password" : "current-password"} value={registering ? register.password : login.password} onChange={(e) => registering ? setRegister({ ...register, password: e.target.value }) : setLogin({ ...login, password: e.target.value })} placeholder="Tối thiểu 8 ký tự" /></label>
            {error && <div className="auth-error" id="auth-error" role="alert">{error}</div>}
            <button className="auth-submit" disabled={busy}>
              {busy ? <LoaderCircle className="spin" size={18} aria-hidden="true" /> : <LockKeyhole size={17} aria-hidden="true" />}
              {busy ? "Đang xác thực..." : registering ? "Tạo tài khoản" : "Đăng nhập an toàn"}
              {!busy && <ArrowRight size={17} aria-hidden="true" />}
            </button>
          </form>
          {!registering && SHOW_DEMO_ACCOUNT && <p className="approver-hint">Demo approver: <strong>approver@nexadesk.local</strong> / <strong>ChangeMe123!</strong></p>}
        </div>
      </section>
    </main>
  );
}
