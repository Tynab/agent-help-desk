import { CircleCheck, LoaderCircle, ShieldAlert, XCircle } from "lucide-react";
import clsx from "clsx";
import type { CaseStatus } from "@/lib/types";

export const statusLabels: Record<CaseStatus, string> = {
  processing: "Đang xử lý",
  pending_approval: "Chờ duyệt",
  completed: "Hoàn tất",
  rejected: "Từ chối",
  failed: "Thất bại",
};

const icons: Record<CaseStatus, typeof CircleCheck> = {
  processing: LoaderCircle,
  pending_approval: ShieldAlert,
  completed: CircleCheck,
  rejected: XCircle,
  failed: XCircle,
};

export function StatusPill({ status }: { status: CaseStatus }) {
  const Icon = icons[status] ?? CircleCheck;
  return (
    <span className={clsx("status-pill", status)}>
      <Icon size={13} aria-hidden="true" className={status === "processing" ? "spin" : undefined} /> {statusLabels[status] ?? status}
    </span>
  );
}
