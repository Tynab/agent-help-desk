import type { ServiceCase, User } from "@/lib/types";

export const employee: User = {
  id: "user-1",
  email: "an@company.com",
  employee_id: "EMP-1",
  full_name: "Nguyễn Minh An",
  department: "Sales",
  role: "employee",
  created_at: "2026-12-18T08:00:00Z",
};

export const approver: User = { ...employee, id: "user-2", email: "approver@company.com", employee_id: "SEC-APPROVER", full_name: "Security Approver", role: "approver" };

export function makeCase(overrides: Partial<ServiceCase> = {}): ServiceCase {
  return {
    id: "3f2a9c10-0000-4000-8000-000000000001",
    created_at: "2026-12-18T08:00:00Z",
    updated_at: "2026-12-18T08:00:00Z",
    employee_id: employee.employee_id,
    employee_name: employee.full_name,
    department: employee.department,
    request: "Tôi vừa làm mất laptop có dữ liệu khách hàng.",
    asset_id: "LT-8842",
    category: "security",
    urgency: "critical",
    confidence: 0.92,
    policy_context: "Thiết bị mất phải được khóa ngay.",
    action_plan: ["Khóa thiết bị", "Thu hồi phiên đăng nhập"],
    approval_required: true,
    approval_reason: "Hành động bảo mật cần người duyệt.",
    approval_status: "pending",
    reviewer: "",
    approval_note: "",
    execution_result: "",
    final_response: "",
    status: "pending_approval",
    trace: ["classify_request", "retrieve_policy", "create_action_plan", "assess_risk"],
    interrupt_payload: { type: "approval", title: "Khóa thiết bị LT-8842", reason: "Rủi ro cao", actions: ["Khóa thiết bị"] },
    ...overrides,
  };
}
