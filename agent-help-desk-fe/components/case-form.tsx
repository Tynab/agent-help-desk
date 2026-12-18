"use client";

import { ArrowRight, Laptop, LoaderCircle, ReceiptText, ShieldAlert, WifiOff } from "lucide-react";
import { useState } from "react";
import type { CaseCreate, User } from "@/lib/types";

export const REQUEST_MIN_LENGTH = 12;
export const REQUEST_MAX_LENGTH = 4000;
const ASSET_MAX_LENGTH = 100;

const examples = [
  {
    label: "Mất thiết bị",
    icon: ShieldAlert,
    request: "Tôi vừa làm mất laptop có dữ liệu khách hàng, cần khóa thiết bị và tài khoản ngay lập tức.",
    asset: "LT-8842",
  },
  {
    label: "Lỗi VPN",
    icon: WifiOff,
    request: "Tôi không đăng nhập được VPN từ sáng nay và không thể truy cập hệ thống bán hàng.",
    asset: "LT-1024",
  },
  {
    label: "Hoàn chi phí",
    icon: ReceiptText,
    request: "Khoản công tác phí tháng này của tôi vẫn chưa được hoàn dù đã nộp đủ hóa đơn.",
    asset: "",
  },
];

const initial = { request: "", asset_id: "" };

/** `onSubmit` resolves to true when the case was created, so the form can clear itself. */
export function CaseForm({ busy, user, onSubmit }: { busy: boolean; user: User; onSubmit: (value: CaseCreate) => Promise<boolean> }) {
  const [form, setForm] = useState(initial);
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const request = form.request.trim();
    if (request.length < REQUEST_MIN_LENGTH) {
      setError(`Hãy mô tả yêu cầu ít nhất ${REQUEST_MIN_LENGTH} ký tự.`);
      return;
    }
    setError("");
    const created = await onSubmit({ request, asset_id: form.asset_id.trim() || null });
    if (created) setForm(initial);
  }

  return (
    <section className="request-card" id="new-request" aria-labelledby="new-request-title">
      <div className="section-heading">
        <span className="heading-icon"><Laptop size={20} aria-hidden="true" /></span>
        <div><span className="section-kicker">NEW REQUEST</span><h2 id="new-request-title">Tạo yêu cầu hỗ trợ</h2></div>
      </div>

      <div className="example-row">
        {examples.map((example) => {
          const Icon = example.icon;
          return (
            <button
              key={example.label}
              type="button"
              onClick={() => { setForm({ request: example.request, asset_id: example.asset }); setError(""); }}
            >
              <Icon size={15} aria-hidden="true" /> {example.label}
            </button>
          );
        })}
      </div>

      <form onSubmit={submit} noValidate>
        <div className="form-grid">
          <label><span>Mã nhân viên</span><input value={user.employee_id} readOnly /></label>
          <label><span>Họ và tên</span><input value={user.full_name} readOnly /></label>
          <label><span>Phòng ban</span><input value={user.department} readOnly /></label>
          <label><span>Mã thiết bị <em>tuỳ chọn</em></span><input placeholder="VD: LT-8842" maxLength={ASSET_MAX_LENGTH} value={form.asset_id} onChange={(e) => setForm({ ...form, asset_id: e.target.value })} /></label>
          <label className="wide">
            <span>Mô tả yêu cầu <em>{form.request.length}/{REQUEST_MAX_LENGTH}</em></span>
            <textarea
              rows={5}
              placeholder="Mô tả sự cố, thời điểm và mức độ ảnh hưởng..."
              maxLength={REQUEST_MAX_LENGTH}
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? "case-form-error" : undefined}
              value={form.request}
              onChange={(e) => setForm({ ...form, request: e.target.value })}
            />
          </label>
        </div>
        {error && <p className="form-error" id="case-form-error" role="alert">{error}</p>}
        <button className="submit-button" disabled={busy}>
          {busy ? <LoaderCircle className="spin" size={18} aria-hidden="true" /> : <span className="spark-mark" aria-hidden="true">✦</span>}
          {busy ? "Đang gửi yêu cầu..." : "Gửi vào AI workflow"}
          {!busy && <ArrowRight size={17} aria-hidden="true" />}
        </button>
      </form>
    </section>
  );
}
