"use client";

import { Activity, Bell, Bot, ChevronRight, Gauge, LayoutDashboard, LogOut, Plus, ShieldCheck, Sparkles, TicketCheck, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, DOCS_URL, isConflict, isUnauthorized } from "@/lib/api";
import type { CaseCreate, DashboardStats, Health, ServiceCase, User } from "@/lib/types";
import { CaseDetail } from "./case-detail";
import { CaseForm } from "./case-form";
import { StatusPill } from "./status-pill";

const emptyStats: DashboardStats = { total: 0, completed: 0, pending_approval: 0, critical: 0, automation_rate: 0 };
/** Refresh quickly while a workflow is running, slowly otherwise (only while the tab is visible). */
const FAST_POLL_MS = 4_000;
const SLOW_POLL_MS = 20_000;

const views = ["overview", "requests", "approvals", "workflow"] as const;
type DeskView = (typeof views)[number];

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

/** Read the view and selected case from the address bar, so a reload or a shared link opens the same screen. */
function readLocation(): { view: DeskView; caseId: string | null } {
  if (typeof window === "undefined") return { view: "overview", caseId: null };
  const params = new URLSearchParams(window.location.search);
  const view = params.get("view");
  return { view: views.includes(view as DeskView) ? (view as DeskView) : "overview", caseId: params.get("case") };
}

function writeLocation(view: DeskView, caseId: string | null) {
  const params = new URLSearchParams(window.location.search);
  if (view === "overview") params.delete("view"); else params.set("view", view);
  if (caseId) params.set("case", caseId); else params.delete("case");
  const query = params.toString();
  const next = `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`;
  if (next !== `${window.location.pathname}${window.location.search}${window.location.hash}`) {
    window.history.replaceState(window.history.state, "", next);
  }
}

export function formatCaseTime(value: string, now = new Date()): string {
  const date = new Date(value);
  const time = date.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
  return date.toDateString() === now.toDateString() ? time : `${date.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })} ${time}`;
}

export function ServiceDesk({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [initialLocation] = useState(readLocation);
  const [cases, setCases] = useState<ServiceCase[]>([]);
  const [totalCases, setTotalCases] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(initialLocation.caseId);
  const [stats, setStats] = useState(emptyStats);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthChecked, setHealthChecked] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [activeView, setActiveView] = useState<DeskView>(initialLocation.view);
  // Each refresh gets a number; a slow response that comes back after a newer one is ignored.
  const latestRefresh = useRef(0);

  // An expired or revoked token ends the session instead of showing a generic error.
  const handleError = useCallback((reason: unknown, fallback: string) => {
    if (isUnauthorized(reason)) {
      onLogout();
      return;
    }
    setError(reason instanceof Error ? reason.message : fallback);
  }, [onLogout]);

  const refresh = useCallback(async () => {
    const run = ++latestRefresh.current;
    // Health is informational, so it is loaded alongside but never blocks the cases from showing.
    const [casesResult, statsResult, healthResult] = await Promise.allSettled([api.listCases(), api.stats(), api.health()]);
    if (run !== latestRefresh.current) return;
    setHealthChecked(true);
    setHealth(healthResult.status === "fulfilled" ? healthResult.value : null);
    if (casesResult.status === "rejected") {
      handleError(casesResult.reason, "Không thể kết nối backend");
      return;
    }
    setCases(casesResult.value.items);
    setTotalCases(casesResult.value.total);
    if (statsResult.status === "fulfilled") setStats(statsResult.value);
    setLoaded(true);
    setError("");
  }, [handleError]);

  // First load.
  useEffect(() => {
    const timeoutId = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timeoutId);
  }, [refresh]);

  // Keep the dashboard current: poll while the tab is visible, and refresh when the user comes back to it.
  const hasRunningCase = cases.some((item) => item.status === "processing");
  useEffect(() => {
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") void refresh();
    }, hasRunningCase ? FAST_POLL_MS : SLOW_POLL_MS);
    function onVisible() {
      if (document.visibilityState === "visible") void refresh();
    }
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
    };
  }, [hasRunningCase, refresh]);

  const pendingCases = cases.filter((item) => item.status === "pending_approval");
  const visibleCases = activeView === "approvals" ? pendingCases : cases;
  // Keep the chosen case when it is in the current list; otherwise fall back to the first one.
  const selected = visibleCases.find((item) => item.id === selectedId) ?? (activeView === "approvals" ? null : visibleCases[0] ?? null);

  useEffect(() => {
    writeLocation(activeView, selected?.id ?? null);
  }, [activeView, selected?.id]);

  /** Put a case returned by a write into the list straight away, before the next refresh lands. */
  function upsert(item: ServiceCase) {
    latestRefresh.current += 1;
    setCases((current) => current.some((existing) => existing.id === item.id)
      ? current.map((existing) => (existing.id === item.id ? item : existing))
      : [item, ...current]);
    setSelectedId(item.id);
  }

  async function createCase(payload: CaseCreate): Promise<boolean> {
    setBusy(true); setError(""); setNotice("");
    try {
      upsert(await api.createCase(payload));
      setNotice("Đã gửi yêu cầu. Workflow đang xử lý và trang sẽ tự cập nhật.");
      void refresh();
      return true;
    } catch (reason) {
      handleError(reason, "Không thể tạo case");
      return false;
    } finally { setBusy(false); }
  }

  async function decide(approved: boolean, note: string): Promise<boolean> {
    if (!selected) return false;
    setBusy(true); setError(""); setNotice("");
    try {
      upsert(await api.approveCase(selected.id, approved, note));
      setNotice(approved ? "Đã phê duyệt. Workflow đang tiếp tục." : "Đã từ chối yêu cầu.");
      void refresh();
      return true;
    } catch (reason) {
      if (isConflict(reason)) void refresh();
      handleError(reason, "Không thể cập nhật phê duyệt");
      return false;
    } finally { setBusy(false); }
  }

  async function retry() {
    if (!selected) return;
    setBusy(true); setError(""); setNotice("");
    try {
      upsert(await api.retryCase(selected.id));
      setNotice("Đang chạy lại workflow từ bước bị lỗi.");
      void refresh();
    } catch (reason) {
      if (isConflict(reason)) void refresh();
      handleError(reason, "Không thể chạy lại case");
    } finally { setBusy(false); }
  }

  function navigate(view: DeskView) {
    setActiveView(view);
    if (view === "approvals" && !pendingCases.some((item) => item.id === selectedId)) {
      setSelectedId(pendingCases[0]?.id ?? null);
    }
    window.scrollTo({ top: 0 });
  }

  function openCase(item: ServiceCase, view: DeskView = "requests") {
    setSelectedId(item.id);
    setActiveView(view);
    window.scrollTo({ top: 0 });
  }

  function createNewRequest() {
    setActiveView("overview");
    window.setTimeout(() => {
      const form = document.getElementById("new-request");
      form?.scrollIntoView();
      form?.querySelector("textarea")?.focus();
    }, 0);
  }

  const canApprove = user.role === "approver" || user.role === "admin";
  const detail = (
    <CaseDetail
      item={selected}
      busy={busy}
      canApprove={canApprove}
      currentEmployeeId={user.employee_id}
      onDecision={decide}
      onRetry={retry}
    />
  );
  const currentMeta = pageMeta[activeView];
  const listNote = totalCases > cases.length ? `Đang hiện ${cases.length} yêu cầu mới nhất trong tổng số ${totalCases}` : `${totalCases} yêu cầu có thể truy cập`;

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span><Sparkles size={22} aria-hidden="true" /></span><div><strong>NexaDesk</strong><small>AI SERVICE OPERATIONS</small></div></div>
        <nav aria-label="Điều hướng chính">
          <NavButton view="overview" active={activeView} onSelect={navigate}><LayoutDashboard size={18} aria-hidden="true" /> Tổng quan</NavButton>
          <NavButton view="requests" active={activeView} onSelect={navigate}><TicketCheck size={18} aria-hidden="true" /> Yêu cầu <em>{stats.total}</em></NavButton>
          <NavButton view="approvals" active={activeView} onSelect={navigate}><ShieldCheck size={18} aria-hidden="true" /> Phê duyệt <em className="attention">{stats.pending_approval}</em></NavButton>
          <NavButton view="workflow" active={activeView} onSelect={navigate}><Activity size={18} aria-hidden="true" /> Workflow trace</NavButton>
        </nav>
        <div className="sidebar-label"><span>YÊU CẦU GẦN ĐÂY</span><button type="button" title="Tạo yêu cầu mới" aria-label="Tạo yêu cầu mới" onClick={createNewRequest}><Plus size={14} aria-hidden="true" /></button></div>
        <div className="case-list">
          {loaded && cases.length === 0 && <p>Chưa có yêu cầu nào</p>}
          {!loaded && <p>Đang tải...</p>}
          {cases.map((item) => (
            <button type="button" key={item.id} className={selected?.id === item.id ? "selected" : ""} aria-current={selected?.id === item.id ? "true" : undefined} onClick={() => openCase(item)}>
              <span className="case-list-text"><span>{item.request}</span><small>{item.category?.toUpperCase() ?? "NEW"} · {formatCaseTime(item.created_at)}</small></span>
              <StatusPill status={item.status} />
            </button>
          ))}
        </div>
        <div className="sidebar-footer">
          <span className={`system-dot ${health?.status === "ok" ? "online" : ""}`} aria-hidden="true" />
          <div>
            <strong>LangGraph runtime</strong>
            <small>{health ? `${health.mode.toUpperCase()} · ${health.model}${health.database === "ok" ? "" : " · DB lỗi"}` : healthChecked ? "Không đọc được trạng thái" : "Đang kết nối..."}</small>
          </div>
        </div>
      </aside>

      <section className="main-content">
        <header className="topbar">
          <div><span className="page-kicker">{currentMeta.kicker}</span><h1>{currentMeta.title}</h1><p className="page-description">{currentMeta.description}</p></div>
          <div className="top-actions">
            <button type="button" className="notification" title="Yêu cầu chờ phê duyệt" aria-label={`${stats.pending_approval} yêu cầu chờ phê duyệt`} onClick={() => navigate("approvals")}><Bell size={18} aria-hidden="true" />{stats.pending_approval > 0 && <i />}</button>
            <div className="profile-chip"><div className="avatar" aria-hidden="true">{user.full_name.split(" ").filter(Boolean).slice(-2).map((part) => part[0]).join("").toUpperCase()}</div><div><strong>{user.full_name}</strong><small>{user.role}</small></div></div>
            <button type="button" title="Đăng xuất" aria-label="Đăng xuất" onClick={onLogout}><LogOut size={17} aria-hidden="true" /></button>
          </div>
        </header>

        {error && <div className="error-banner" role="alert"><TriangleAlert size={17} aria-hidden="true" /><span><strong>Không thể hoàn tất thao tác.</strong> {error}</span><button type="button" onClick={() => void refresh()}>Thử lại</button></div>}
        <p className="notice-banner" role="status" aria-live="polite">{notice}</p>

        {activeView === "overview" && <>
          <section className="metric-grid" aria-label="Chỉ số vận hành">
            <Metric icon={TicketCheck} label="Tổng yêu cầu" value={stats.total} note="bạn có thể truy cập" color="blue" />
            <Metric icon={ShieldCheck} label="Đã xử lý" value={stats.completed} note="workflow hoàn tất" color="green" />
            <Metric icon={Gauge} label="Tự động hóa" value={`${stats.automation_rate}%`} note="không cần phê duyệt" color="violet" />
            <Metric icon={TriangleAlert} label="Critical" value={stats.critical} note={`${stats.pending_approval} đang chờ duyệt`} color="orange" />
          </section>
          <div className="content-grid"><CaseForm busy={busy} user={user} onSubmit={createCase} />{detail}</div>
        </>}

        {activeView === "requests" && <QueueWorkspace title="Danh sách yêu cầu" subtitle={listNote} items={cases} selected={selected} empty="Chưa có yêu cầu nào. Hãy tạo yêu cầu đầu tiên từ trang Tổng quan." onSelect={(item) => openCase(item, "requests")} detail={detail} />}

        {activeView === "approvals" && <QueueWorkspace title="Hàng đợi phê duyệt" subtitle={`${pendingCases.length} workflow đang chờ quyết định`} items={pendingCases} selected={selected} empty="Không có workflow nào đang chờ phê duyệt." onSelect={(item) => openCase(item, "approvals")} detail={detail} />}

        {activeView === "workflow" && <QueueWorkspace title="Workflow executions" subtitle="Chọn case để kiểm tra execution trace" items={cases} selected={selected} empty="Chưa có workflow execution để hiển thị." onSelect={(item) => openCase(item, "workflow")} detail={detail} />}

        <footer><span><Bot size={15} aria-hidden="true" /> Powered by LangGraph{health?.mode === "openai" ? " + OpenAI" : " · demo mode"}</span><a href={DOCS_URL} target="_blank" rel="noopener noreferrer">API documentation <ChevronRight size={14} aria-hidden="true" /></a></footer>
      </section>
    </main>
  );
}

function NavButton({ view, active, onSelect, children }: { view: DeskView; active: DeskView; onSelect: (view: DeskView) => void; children: React.ReactNode }) {
  const current = view === active;
  return <button type="button" className={current ? "active" : ""} aria-current={current ? "page" : undefined} onClick={() => onSelect(view)}>{children}</button>;
}

function Metric({ icon: Icon, label, value, note, color }: { icon: typeof TicketCheck; label: string; value: string | number; note: string; color: string }) {
  return <article className="metric"><span className={`metric-icon ${color}`}><Icon size={19} aria-hidden="true" /></span><div><small>{label}</small><strong>{value}</strong><p>{note}</p></div></article>;
}

function QueueWorkspace({ title, subtitle, items, selected, empty, onSelect, detail }: { title: string; subtitle: string; items: ServiceCase[]; selected: ServiceCase | null; empty: string; onSelect: (item: ServiceCase) => void; detail: React.ReactNode }) {
  return (
    <section className="queue-workspace">
      <aside className="queue-panel" aria-label={title}>
        <div className="queue-heading"><div><span className="section-kicker">CASE QUEUE</span><h2>{title}</h2><p>{subtitle}</p></div></div>
        <div className="queue-list">
          {items.length === 0 && <div className="queue-empty"><TicketCheck size={28} aria-hidden="true" /><strong>Hàng đợi trống</strong><p>{empty}</p></div>}
          {items.map((item) => (
            <button type="button" key={item.id} className={selected?.id === item.id ? "active" : ""} aria-current={selected?.id === item.id ? "true" : undefined} onClick={() => onSelect(item)}>
              <span className="queue-item-text"><strong>{item.request}</strong><span>#{item.id.slice(0, 8).toUpperCase()} · {item.category?.toUpperCase() ?? "NEW"} · {formatCaseTime(item.created_at)}</span></span>
              <StatusPill status={item.status} />
            </button>
          ))}
        </div>
      </aside>
      <div className="queue-detail">{detail}</div>
    </section>
  );
}
