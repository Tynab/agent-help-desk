"use client";

import { ArrowRight, Laptop, LoaderCircle, ReceiptText, ShieldAlert, WifiOff } from "lucide-react";
import { useState } from "react";
import type { CaseCreate, User } from "@/lib/types";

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

const initial: CaseCreate = {
  request: "",
  asset_id: "",
};

export function CaseForm({ busy, user, onSubmit }: { busy: boolean; user: User; onSubmit: (value: CaseCreate) => Promise<void> }) {
  const [form, setForm] = useState(initial);
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (form.request.trim().length < 12) {
      setError("Hãy mô tả yêu cầu ít nhất 12 ký tự.");
      return;
    }
    setError("");
    await onSubmit({ ...form, asset_id: form.asset_id || null });
  }

  return (
    <section className="request-card" id="new-request">
      <div className="section-heading">
        <span className="heading-icon"><Laptop size={20} /></span>
        <div><span className="section-kicker">NEW REQUEST</span><h2>Tạo yêu cầu hỗ trợ</h2></div>
      </div>

      <div className="example-row">
        {examples.map((example) => {
          const Icon = example.icon;
          return (
            <button
              key={example.label}
              type="button"
              onClick={() => setForm({ ...form, request: example.request, asset_id: example.asset })}
            >
              <Icon size={15} /> {example.label}
            </button>
          );
        })}
      </div>

      <form onSubmit={submit}>
        <div className="form-grid">
          <label><span>Mã nhân viên</span><input value={user.employee_id} readOnly /></label>
          <label><span>Họ và tên</span><input value={user.full_name} readOnly /></label>
          <label><span>Phòng ban</span><input value={user.department} readOnly /></label>
          <label><span>Mã thiết bị <em>tuỳ chọn</em></span><input placeholder="VD: LT-8842" value={form.asset_id ?? ""} onChange={(e) => setForm({ ...form, asset_id: e.target.value })} /></label>
          <label className="wide"><span>Mô tả yêu cầu</span><textarea rows={5} placeholder="Mô tả sự cố, thời điểm và mức độ ảnh hưởng..." value={form.request} onChange={(e) => setForm({ ...form, request: e.target.value })} /></label>
        </div>
        {error && <p className="form-error">{error}</p>}
        <button className="submit-button" disabled={busy}>
          {busy ? <LoaderCircle className="spin" size={18} /> : <SparkIcon />}
          {busy ? "LangGraph đang xử lý..." : "Gửi vào AI workflow"}
          {!busy && <ArrowRight size={17} />}
        </button>
      </form>
    </section>
  );
}

function SparkIcon() {
  return <span className="spark-mark">✦</span>;
}
