"use client";

import { AlertTriangle, Bot, Check, ClipboardList, FileText, LoaderCircle, ShieldCheck, UserCheck, X } from "lucide-react";
import type { ServiceCase } from "@/lib/types";
import { StatusPill } from "./status-pill";
import { Workflow } from "./workflow";

const categoryLabel: Record<NonNullable<ServiceCase["category"]>, string> = { it: "IT Support", hr: "People Ops", finance: "Finance", security: "Security", general: "General" };

export function CaseDetail({ item, busy, canApprove, onDecision }: { item: ServiceCase | null; busy: boolean; canApprove: boolean; onDecision: (approved: boolean) => Promise<void> }) {
  if (!item) {
    return (
      <section className="detail-card empty-detail">
        <div className="empty-orbit"><Bot size={34} /><i /><i /></div>
        <span className="section-kicker">LANGGRAPH WORKSPACE</span>
        <h2>Một workflow có kiểm soát,<br />không chỉ là một chatbot</h2>
        <p>Chọn tình huống mẫu hoặc nhập yêu cầu mới. Bạn sẽ thấy từng node phân loại, tra policy, đánh giá rủi ro và chờ con người phê duyệt khi cần.</p>
        <div className="capability-list"><span>Stateful</span><span>Conditional routing</span><span>Human-in-the-loop</span><span>Audit trace</span></div>
      </section>
    );
  }

  return (
    <section className="detail-card">
      <header className="case-header">
        <div>
          <span className="case-id">CASE #{item.id.slice(0, 8).toUpperCase()}</span>
          <h2>{item.request}</h2>
          <p>{item.employee_name} · {item.department} · {new Date(item.created_at).toLocaleString("vi-VN")}</p>
        </div>
        <StatusPill status={item.status} />
      </header>

      <div className="classification-strip">
        <div><span>NHÓM XỬ LÝ</span><strong>{item.category ? categoryLabel[item.category] : "—"}</strong></div>
        <div><span>MỨC ĐỘ</span><strong className={`urgency ${item.urgency}`}>{item.urgency?.toUpperCase() ?? "—"}</strong></div>
        <div><span>ĐỘ TIN CẬY</span><strong>{item.confidence != null ? `${Math.round(item.confidence * 100)}%` : "—"}</strong></div>
        <div><span>EXECUTION</span><strong>{item.approval_required ? "Human gate" : "Auto"}</strong></div>
      </div>

      <div className="workflow-wrap"><div className="panel-title"><ClipboardList size={16} /> Execution trace</div><Workflow trace={item.trace} approvalRequired={item.approval_required} /></div>

      {item.status === "pending_approval" && (
        <div className="approval-panel">
          <div className="approval-icon"><AlertTriangle size={22} /></div>
          <div className="approval-copy">
            <span className="section-kicker">HUMAN APPROVAL REQUIRED</span>
            <h3>{item.interrupt_payload?.title}</h3>
            <p>{item.interrupt_payload?.reason}</p>
            <ul>{item.interrupt_payload?.actions.map((action, index) => <li key={`${index}-${action}`}>{action}</li>)}</ul>
            {canApprove ? (
              <div className="approval-actions">
                <button className="reject" disabled={busy} onClick={() => onDecision(false)}><X size={16} /> Từ chối</button>
                <button className="approve" disabled={busy} onClick={() => onDecision(true)}>
                  {busy ? <LoaderCircle className="spin" size={16} /> : <ShieldCheck size={16} />} Phê duyệt & tiếp tục
                </button>
              </div>
            ) : <p className="approval-waiting">Đã chuyển đến Security Approver. Bạn sẽ thấy kết quả sau khi yêu cầu được duyệt.</p>}
          </div>
        </div>
      )}

      {item.approval_required && item.reviewer && (
        <article className="info-panel review-panel">
          <div className="panel-title"><UserCheck size={16} /> Quyết định phê duyệt</div>
          <p>
            <strong>{item.approval_status === "approved" ? "Đã phê duyệt" : "Đã từ chối"}</strong> bởi {item.reviewer}
            {item.approval_note ? ` · “${item.approval_note}”` : ""}
          </p>
        </article>
      )}

      <div className="detail-grid">
        <article className="info-panel"><div className="panel-title"><FileText size={16} /> Policy context</div><p>{item.policy_context}</p></article>
        <article className="info-panel"><div className="panel-title"><ClipboardList size={16} /> Action plan</div><ol>{item.action_plan.map((step, index) => <li key={`${index}-${step}`}>{step}</li>)}</ol></article>
      </div>

      {item.final_response && (
        <article className="result-panel">
          <div className="result-icon"><Check size={19} /></div>
          <div><span className="section-kicker">AI SERVICE UPDATE</span><p>{item.final_response}</p></div>
        </article>
      )}
    </section>
  );
}
