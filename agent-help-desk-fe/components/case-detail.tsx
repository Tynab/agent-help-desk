"use client";

import { AlertTriangle, Bot, Check, ClipboardList, FileText, LoaderCircle, RotateCcw, ShieldCheck, UserCheck, X, XCircle } from "lucide-react";
import { useState } from "react";
import type { ServiceCase } from "@/lib/types";
import { StatusPill } from "./status-pill";
import { Workflow } from "./workflow";

const categoryLabel: Record<NonNullable<ServiceCase["category"]>, string> = { it: "IT Support", hr: "People Ops", finance: "Finance", security: "Security", general: "General" };
export const REJECT_NOTE_MIN_LENGTH = 3;
const NOTE_MAX_LENGTH = 1000;

type CaseDetailProps = {
  item: ServiceCase | null;
  busy: boolean;
  /** The signed-in user is an approver or admin. */
  canApprove: boolean;
  /** Employee id of the signed-in user; approvers cannot decide on their own requests. */
  currentEmployeeId: string;
  onDecision: (approved: boolean, note: string) => Promise<boolean>;
  onRetry: () => Promise<void>;
};

export function CaseDetail({ item, busy, canApprove, currentEmployeeId, onDecision, onRetry }: CaseDetailProps) {
  if (!item) {
    return (
      <section className="detail-card empty-detail">
        <div className="empty-orbit"><Bot size={34} aria-hidden="true" /><i /><i /></div>
        <span className="section-kicker">LANGGRAPH WORKSPACE</span>
        <h2>Một workflow có kiểm soát,<br />không chỉ là một chatbot</h2>
        <p>Chọn tình huống mẫu hoặc nhập yêu cầu mới. Bạn sẽ thấy từng node phân loại, tra policy, đánh giá rủi ro và chờ con người phê duyệt khi cần.</p>
        <div className="capability-list"><span>Stateful</span><span>Conditional routing</span><span>Human-in-the-loop</span><span>Audit trace</span></div>
      </section>
    );
  }

  const ownCase = item.employee_id === currentEmployeeId;
  const decided = item.approval_status === "approved" || item.approval_status === "rejected";

  return (
    <section className="detail-card" aria-labelledby="case-title">
      <header className="case-header">
        <div>
          <span className="case-id">CASE #{item.id.slice(0, 8).toUpperCase()}</span>
          <h2 id="case-title">{item.request}</h2>
          <p>{item.employee_name} · {item.department} · {new Date(item.created_at).toLocaleString("vi-VN")}{item.asset_id ? ` · ${item.asset_id}` : ""}</p>
        </div>
        <StatusPill status={item.status} />
      </header>

      <div className="classification-strip">
        <div><span>NHÓM XỬ LÝ</span><strong>{item.category ? categoryLabel[item.category] : "—"}</strong></div>
        <div><span>MỨC ĐỘ</span><strong className={item.urgency ? `urgency ${item.urgency}` : undefined}>{item.urgency?.toUpperCase() ?? "—"}</strong></div>
        <div><span>ĐỘ TIN CẬY</span><strong>{item.confidence != null ? `${Math.round(item.confidence * 100)}%` : "—"}</strong></div>
        <div><span>EXECUTION</span><strong>{item.approval_required ? "Human gate" : "Auto"}</strong></div>
      </div>

      <div className="workflow-wrap"><div className="panel-title"><ClipboardList size={16} aria-hidden="true" /> Execution trace</div><Workflow trace={item.trace} approvalRequired={item.approval_required} running={item.status === "processing"} /></div>

      {item.status === "processing" && (
        <div className="processing-panel" role="status">
          <LoaderCircle className="spin" size={18} aria-hidden="true" />
          <p><strong>Workflow đang chạy.</strong> Trang sẽ tự cập nhật khi có kết quả.</p>
        </div>
      )}

      {item.status === "failed" && (
        <div className="failed-panel" role="alert">
          <XCircle size={20} aria-hidden="true" />
          <div>
            <strong>Workflow dừng giữa chừng.</strong>
            <p>{item.final_response || item.execution_result || "Đã có lỗi khi xử lý yêu cầu."}</p>
            <button type="button" disabled={busy} onClick={() => void onRetry()}>
              {busy ? <LoaderCircle className="spin" size={15} aria-hidden="true" /> : <RotateCcw size={15} aria-hidden="true" />} Chạy lại từ bước bị lỗi
            </button>
          </div>
        </div>
      )}

      {item.status === "pending_approval" && (
        <div className="approval-panel">
          <div className="approval-icon"><AlertTriangle size={22} aria-hidden="true" /></div>
          <div className="approval-copy">
            <span className="section-kicker">HUMAN APPROVAL REQUIRED</span>
            <h3>{item.interrupt_payload?.title ?? "Cần phê duyệt trước khi thực thi"}</h3>
            <p>{item.interrupt_payload?.reason ?? item.approval_reason}</p>
            <ul>{(item.interrupt_payload?.actions ?? item.action_plan).map((action, index) => <li key={`${index}-${action}`}>{action}</li>)}</ul>
            {canApprove && !ownCase && <ApprovalForm key={item.id} busy={busy} onDecision={onDecision} />}
            {canApprove && ownCase && <p className="approval-waiting">Đây là yêu cầu của bạn, nên cần một người duyệt khác quyết định.</p>}
            {!canApprove && <p className="approval-waiting">Đã chuyển đến Security Approver. Bạn sẽ thấy kết quả sau khi yêu cầu được duyệt.</p>}
          </div>
        </div>
      )}

      {item.approval_required && item.reviewer && decided && (
        <article className="info-panel review-panel">
          <div className="panel-title"><UserCheck size={16} aria-hidden="true" /> Quyết định phê duyệt</div>
          <p>
            <strong>{item.approval_status === "approved" ? "Đã phê duyệt" : "Đã từ chối"}</strong> bởi {item.reviewer}
            {item.approval_note ? ` · “${item.approval_note}”` : ""}
          </p>
        </article>
      )}

      <div className="detail-grid">
        <article className="info-panel"><div className="panel-title"><FileText size={16} aria-hidden="true" /> Policy context</div><p>{item.policy_context || "—"}</p></article>
        <article className="info-panel">
          <div className="panel-title"><ClipboardList size={16} aria-hidden="true" /> Action plan</div>
          {item.action_plan.length > 0 ? <ol>{item.action_plan.map((step, index) => <li key={`${index}-${step}`}>{step}</li>)}</ol> : <p>—</p>}
        </article>
      </div>

      {item.final_response && item.status !== "failed" && (
        <article className="result-panel">
          <div className="result-icon"><Check size={19} aria-hidden="true" /></div>
          <div><span className="section-kicker">AI SERVICE UPDATE</span><p>{item.final_response}</p></div>
        </article>
      )}
    </section>
  );
}

function ApprovalForm({ busy, onDecision }: { busy: boolean; onDecision: (approved: boolean, note: string) => Promise<boolean> }) {
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  async function decide(approved: boolean) {
    if (!approved && note.trim().length < REJECT_NOTE_MIN_LENGTH) {
      setError("Hãy ghi lý do từ chối để người gửi biết cần làm gì tiếp.");
      return;
    }
    setError("");
    if (await onDecision(approved, note)) setNote("");
  }

  return (
    <div className="approval-form">
      <label>
        <span>Ghi chú cho người gửi <em>bắt buộc khi từ chối</em></span>
        <textarea
          rows={2}
          maxLength={NOTE_MAX_LENGTH}
          value={note}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "approval-error" : undefined}
          onChange={(e) => setNote(e.target.value)}
          placeholder="VD: Đã xác minh với quản lý trực tiếp."
        />
      </label>
      {error && <p className="form-error" id="approval-error" role="alert">{error}</p>}
      <div className="approval-actions">
        <button type="button" className="reject" disabled={busy} onClick={() => void decide(false)}><X size={16} aria-hidden="true" /> Từ chối</button>
        <button type="button" className="approve" disabled={busy} onClick={() => void decide(true)}>
          {busy ? <LoaderCircle className="spin" size={16} aria-hidden="true" /> : <ShieldCheck size={16} aria-hidden="true" />} Phê duyệt & tiếp tục
        </button>
      </div>
    </div>
  );
}
