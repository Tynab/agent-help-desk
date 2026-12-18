"use client";

import { ArrowRight, Bot, CheckCircle2, LoaderCircle, LockKeyhole, ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { api } from "@/lib/api";
import type { AuthResponse, LoginInput, RegisterInput } from "@/lib/types";

type Mode = "login" | "register";

// Set NEXT_PUBLIC_SHOW_DEMO_ACCOUNT=false for any deployment that does not use the demo approver.
const SHOW_DEMO_ACCOUNT = process.env.NEXT_PUBLIC_SHOW_DEMO_ACCOUNT !== "false";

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

  return (
    <main className="auth-shell">
      <section className="auth-story">
        <div className="auth-brand"><span><Sparkles size={23} /></span><strong>NexaDesk</strong></div>
        <div className="auth-copy">
          <span className="auth-kicker"><ShieldCheck size={16} /> CONTROLLED AI OPERATIONS</span>
          <h1>Service Desk thông minh.<br />Mọi hành động đều<br /><em>có trách nhiệm.</em></h1>
          <p>LangGraph điều phối từng bước, PostgreSQL lưu toàn bộ state và con người giữ quyền quyết định ở các hành động rủi ro cao.</p>
          <div className="auth-features">
            <span><CheckCircle2 size={15} /> Stateful workflow</span>
            <span><CheckCircle2 size={15} /> Role-based approval</span>
            <span><CheckCircle2 size={15} /> Persistent audit trail</span>
          </div>
        </div>
        <div className="auth-tech"><Bot size={16} /> FastAPI · LangGraph · OpenAI · PostgreSQL</div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <span className="auth-icon"><LockKeyhole size={22} /></span>
          <h2>{mode === "login" ? "Chào mừng trở lại" : "Tạo tài khoản nhân viên"}</h2>
          <p>{mode === "login" ? "Đăng nhập để truy cập Service Operations Console." : "Hồ sơ sẽ được dùng làm danh tính cho mọi service request."}</p>
          <div className="auth-tabs">
            <button type="button" className={mode === "login" ? "active" : ""} onClick={() => { setMode("login"); setError(""); }}>Đăng nhập</button>
            <button type="button" className={mode === "register" ? "active" : ""} onClick={() => { setMode("register"); setError(""); }}>Đăng ký</button>
          </div>
          <form onSubmit={submit} className="auth-form">
            {mode === "register" && (
              <>
                <label><span>Họ và tên</span><input required minLength={2} value={register.full_name} onChange={(e) => setRegister({ ...register, full_name: e.target.value })} placeholder="Nguyễn Minh An" /></label>
                <div className="auth-two">
                  <label><span>Mã nhân viên</span><input required minLength={2} value={register.employee_id} onChange={(e) => setRegister({ ...register, employee_id: e.target.value })} placeholder="EMP-1024" /></label>
                  <label><span>Phòng ban</span><input required minLength={2} value={register.department} onChange={(e) => setRegister({ ...register, department: e.target.value })} placeholder="Sales" /></label>
                </div>
              </>
            )}
            <label><span>Email doanh nghiệp</span><input type="email" required value={mode === "login" ? login.email : register.email} onChange={(e) => mode === "login" ? setLogin({ ...login, email: e.target.value }) : setRegister({ ...register, email: e.target.value })} placeholder="name@company.com" /></label>
            <label><span>Mật khẩu</span><input type="password" required minLength={8} value={mode === "login" ? login.password : register.password} onChange={(e) => mode === "login" ? setLogin({ ...login, password: e.target.value }) : setRegister({ ...register, password: e.target.value })} placeholder="Tối thiểu 8 ký tự" /></label>
            {error && <div className="auth-error">{error}</div>}
            <button className="auth-submit" disabled={busy}>
              {busy ? <LoaderCircle className="spin" size={18} /> : <LockKeyhole size={17} />}
              {busy ? "Đang xác thực..." : mode === "login" ? "Đăng nhập an toàn" : "Tạo tài khoản"}
              {!busy && <ArrowRight size={17} />}
            </button>
          </form>
          {mode === "login" && SHOW_DEMO_ACCOUNT && <p className="approver-hint">Demo approver: <strong>approver@nexadesk.local</strong> / <strong>ChangeMe123!</strong></p>}
        </div>
      </section>
    </main>
  );
}
