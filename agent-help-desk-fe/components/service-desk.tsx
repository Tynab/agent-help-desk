"use client";

import { Activity, Bell, Bot, ChevronRight, Gauge, LayoutDashboard, LogOut, Plus, ShieldCheck, Sparkles, TicketCheck, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, DOCS_URL, isUnauthorized } from "@/lib/api";
import type { CaseCreate, DashboardStats, Health, ServiceCase, User } from "@/lib/types";
import { CaseDetail } from "./case-detail";
import { CaseForm } from "./case-form";
import { StatusPill } from "./status-pill";

const emptyStats: DashboardStats = { total: 0, completed: 0, pending_approval: 0, critical: 0, automation_rate: 0 };
type DeskView = "overview" | "requests" | "approvals" | "workflow";

const pageMeta: Record<DeskView, { kicker: string; title: string; description: string }> = {
  overview: {
    kicker: "SERVICE OPERATIONS / OVERVIEW",
    title: "Điều phối hỗ trợ doanh nghiệp với AI có kiểm soát.",
    description: "Theo dõi sức khỏe vận hành, tạo yêu cầu và xem kết quả xử lý mới nhất.",
  },
  requests: {
    kicker: "SERVICE OPERATIONS / REQUESTS",
    title: "Quản lý toàn bộ yêu cầu hỗ trợ.",
    description: "Chọn một yêu cầu để xem phân loại, policy, action plan và kết quả xử lý.",
  },
  approvals: {
    kicker: "SERVICE OPERATIONS / APPROVALS",
    title: "Kiểm soát các hành động rủi ro cao.",
    description: "Các workflow đang dừng tại human gate được tập trung tại đây để xem xét.",
  },
  workflow: {
    kicker: "SERVICE OPERATIONS / WORKFLOW TRACE",
    title: "Quan sát từng bước LangGraph thực thi.",
    description: "Kiểm tra state, conditional routing và dấu vết xử lý của từng yêu cầu.",
  },
};

export function ServiceDesk({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [cases, setCases] = useState<ServiceCase[]>([]);
  const [selected, setSelected] = useState<ServiceCase | null>(null);
  const [stats, setStats] = useState(emptyStats);
  const [health, setHealth] = useState<Health | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [activeView, setActiveView] = useState<DeskView>("overview");

  // An expired or revoked token ends the session instead of showing a generic error.
  const handleError = useCallback((reason: unknown, fallback: string) => {
    if (isUnauthorized(reason)) {
      onLogout();
      return;
    }
    setError(reason instanceof Error ? reason.message : fallback);
  }, [onLogout]);

  const refresh = useCallback(async () => {
    try {
      const [items, nextStats, nextHealth] = await Promise.all([api.listCases(), api.stats(), api.health()]);
      setCases(items); setStats(nextStats); setHealth(nextHealth);
      setSelected((current) => current ? items.find((item) => item.id === current.id) ?? current : items[0] ?? null);
      setError("");
    } catch (reason) {
      handleError(reason, "Không thể kết nối backend");
    }
  }, [handleError]);

  useEffect(() => {
    let active = true;
    void Promise.all([api.listCases(), api.stats(), api.health()])
      .then(([items, nextStats, nextHealth]) => {
        if (!active) return;
        setCases(items);
        setStats(nextStats);
        setHealth(nextHealth);
        setSelected(items[0] ?? null);
        setError("");
      })
      .catch((reason: unknown) => {
        if (active) handleError(reason, "Không thể kết nối backend");
      });
    return () => { active = false; };
  }, [handleError]);

  async function createCase(payload: CaseCreate) {
    setBusy(true); setError("");
    try {
      const item = await api.createCase(payload);
      setSelected(item);
      await refresh();
      setSelected(item);
    } catch (reason) {
      handleError(reason, "Không thể tạo case");
    } finally { setBusy(false); }
  }

  async function decide(approved: boolean) {
    if (!selected) return;
    setBusy(true); setError("");
    try {
      const item = await api.approveCase(selected.id, approved);
      setSelected(item);
      await refresh();
      setSelected(item);
    } catch (reason) {
      handleError(reason, "Không thể cập nhật phê duyệt");
    } finally { setBusy(false); }
  }

  function navigate(view: DeskView) {
    setActiveView(view);
    if (view === "approvals") {
      setSelected(cases.find((item) => item.status === "pending_approval") ?? null);
    } else if (!selected && cases.length > 0) {
      setSelected(cases[0]);
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openCase(item: ServiceCase, view: DeskView = "requests") {
    setSelected(item);
    setActiveView(view);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function createNewRequest() {
    setActiveView("overview");
    window.setTimeout(() => document.getElementById("new-request")?.scrollIntoView({ behavior: "smooth" }), 0);
  }

  const pendingCases = cases.filter((item) => item.status === "pending_approval");
  const canApprove = user.role === "approver" || user.role === "admin";
  const detail = <CaseDetail item={selected} busy={busy} canApprove={canApprove} onDecision={decide} />;
  const currentMeta = pageMeta[activeView];

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span><Sparkles size={22} /></span><div><strong>NexaDesk</strong><small>AI SERVICE OPERATIONS</small></div></div>
        <nav>
          <button className={activeView === "overview" ? "active" : ""} aria-current={activeView === "overview" ? "page" : undefined} onClick={() => navigate("overview")}><LayoutDashboard size={18} /> Tổng quan</button>
          <button className={activeView === "requests" ? "active" : ""} aria-current={activeView === "requests" ? "page" : undefined} onClick={() => navigate("requests")}><TicketCheck size={18} /> Yêu cầu <em>{stats.total}</em></button>
          <button className={activeView === "approvals" ? "active" : ""} aria-current={activeView === "approvals" ? "page" : undefined} onClick={() => navigate("approvals")}><ShieldCheck size={18} /> Phê duyệt <em className="attention">{stats.pending_approval}</em></button>
          <button className={activeView === "workflow" ? "active" : ""} aria-current={activeView === "workflow" ? "page" : undefined} onClick={() => navigate("workflow")}><Activity size={18} /> Workflow trace</button>
        </nav>
        <div className="sidebar-label"><span>YÊU CẦU GẦN ĐÂY</span><button title="Tạo yêu cầu mới" aria-label="Tạo yêu cầu mới" onClick={createNewRequest}><Plus size={14} /></button></div>
        <div className="case-list">
          {cases.length === 0 && <p>Chưa có yêu cầu nào</p>}
          {cases.map((item) => (
            <button key={item.id} className={selected?.id === item.id ? "selected" : ""} onClick={() => openCase(item)}>
              <div><span>{item.request}</span><small>{item.category?.toUpperCase() ?? "NEW"} · {new Date(item.created_at).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}</small></div>
              <StatusPill status={item.status} />
            </button>
          ))}
        </div>
        <div className="sidebar-footer"><span className={`system-dot ${health ? "online" : ""}`} /><div><strong>LangGraph runtime</strong><small>{health ? `${health.mode.toUpperCase()} · ${health.model}` : "Đang kết nối..."}</small></div></div>
      </aside>

      <section className="main-content">
        <header className="topbar">
          <div><span className="page-kicker">{currentMeta.kicker}</span><h1>{currentMeta.title}</h1><p className="page-description">{currentMeta.description}</p></div>
          <div className="top-actions">
            <button className="notification" title="Yêu cầu chờ phê duyệt" aria-label={`${stats.pending_approval} yêu cầu chờ phê duyệt`} onClick={() => navigate("approvals")}><Bell size={18} />{stats.pending_approval > 0 && <i />}</button>
            <div className="profile-chip"><div className="avatar">{user.full_name.split(" ").slice(-2).map((part) => part[0]).join("").toUpperCase()}</div><div><strong>{user.full_name}</strong><small>{user.role}</small></div></div>
            <button title="Đăng xuất" aria-label="Đăng xuất" onClick={onLogout}><LogOut size={17} /></button>
          </div>
        </header>

        {error && <div className="error-banner"><TriangleAlert size={17} /><span><strong>Không thể hoàn tất thao tác.</strong> {error}</span><button onClick={() => void refresh()}>Thử lại</button></div>}

        {activeView === "overview" && <>
          <section className="metric-grid">
            <Metric icon={TicketCheck} label="Tổng yêu cầu" value={stats.total} note="trong phiên hiện tại" color="blue" />
            <Metric icon={ShieldCheck} label="Đã xử lý" value={stats.completed} note="workflow hoàn tất" color="green" />
            <Metric icon={Gauge} label="Tự động hóa" value={`${stats.automation_rate}%`} note="không cần phê duyệt" color="violet" />
            <Metric icon={TriangleAlert} label="Critical" value={stats.critical} note={`${stats.pending_approval} đang chờ duyệt`} color="orange" />
          </section>
          <div className="content-grid"><CaseForm busy={busy} user={user} onSubmit={createCase} />{detail}</div>
        </>}

        {activeView === "requests" && <QueueWorkspace title="Danh sách yêu cầu" subtitle={`${cases.length} yêu cầu có thể truy cập`} items={cases} selected={selected} empty="Chưa có yêu cầu nào. Hãy tạo yêu cầu đầu tiên từ trang Tổng quan." onSelect={(item) => openCase(item, "requests")} detail={detail} />}

        {activeView === "approvals" && <QueueWorkspace title="Hàng đợi phê duyệt" subtitle={`${pendingCases.length} workflow đang chờ quyết định`} items={pendingCases} selected={selected} empty="Không có workflow nào đang chờ phê duyệt." onSelect={(item) => openCase(item, "approvals")} detail={detail} />}

        {activeView === "workflow" && <QueueWorkspace title="Workflow executions" subtitle="Chọn case để kiểm tra execution trace" items={cases} selected={selected} empty="Chưa có workflow execution để hiển thị." onSelect={(item) => openCase(item, "workflow")} detail={detail} />}

        <footer><span><Bot size={15} /> Powered by LangGraph + OpenAI</span><a href={DOCS_URL} target="_blank" rel="noopener noreferrer">API documentation <ChevronRight size={14} /></a></footer>
      </section>
    </main>
  );
}

function Metric({ icon: Icon, label, value, note, color }: { icon: typeof TicketCheck; label: string; value: string | number; note: string; color: string }) {
  return <article className="metric"><span className={`metric-icon ${color}`}><Icon size={19} /></span><div><small>{label}</small><strong>{value}</strong><p>{note}</p></div></article>;
}

function QueueWorkspace({ title, subtitle, items, selected, empty, onSelect, detail }: { title: string; subtitle: string; items: ServiceCase[]; selected: ServiceCase | null; empty: string; onSelect: (item: ServiceCase) => void; detail: React.ReactNode }) {
  return (
    <section className="queue-workspace">
      <aside className="queue-panel">
        <div className="queue-heading"><div><span className="section-kicker">CASE QUEUE</span><h2>{title}</h2><p>{subtitle}</p></div></div>
        <div className="queue-list">
          {items.length === 0 && <div className="queue-empty"><TicketCheck size={28} /><strong>Hàng đợi trống</strong><p>{empty}</p></div>}
          {items.map((item) => (
            <button key={item.id} className={selected?.id === item.id ? "active" : ""} onClick={() => onSelect(item)}>
              <div><strong>{item.request}</strong><span>#{item.id.slice(0, 8).toUpperCase()} · {item.category?.toUpperCase() ?? "NEW"}</span></div>
              <StatusPill status={item.status} />
            </button>
          ))}
        </div>
      </aside>
      <div className="queue-detail">{detail}</div>
    </section>
  );
}
