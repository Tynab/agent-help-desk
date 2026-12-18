import { CircleCheck, CircleDotDashed, ShieldAlert, XCircle } from "lucide-react";
import clsx from "clsx";
import type { CaseStatus } from "@/lib/types";

const labels: Record<CaseStatus, string> = {
  processing: "Đang xử lý",
  pending_approval: "Chờ duyệt",
  completed: "Hoàn tất",
  rejected: "Từ chối",
  failed: "Thất bại",
};

export function StatusPill({ status }: { status: CaseStatus }) {
  const Icon =
    status === "completed"
      ? CircleCheck
      : status === "pending_approval"
        ? ShieldAlert
        : status === "rejected" || status === "failed"
          ? XCircle
          : CircleDotDashed;
  return (
    <span className={clsx("status-pill", status)}>
      <Icon size={13} /> {labels[status]}
    </span>
  );
}
