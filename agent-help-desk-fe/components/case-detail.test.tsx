import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { approver, employee, makeCase } from "@/test/fixtures";
import { CaseDetail } from "./case-detail";

function renderDetail(overrides: Partial<Parameters<typeof CaseDetail>[0]> = {}) {
  const props = {
    item: makeCase(),
    busy: false,
    canApprove: true,
    currentEmployeeId: approver.employee_id,
    onDecision: vi.fn().mockResolvedValue(true),
    onRetry: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  };
  render(<CaseDetail {...props} />);
  return props;
}

describe("CaseDetail", () => {
  it("asks for a reason before a rejection is sent", async () => {
    const user = userEvent.setup();
    const { onDecision } = renderDetail();
    await user.click(screen.getByRole("button", { name: /Từ chối/ }));
    expect(onDecision).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/lý do từ chối/);

    await user.type(screen.getByRole("textbox"), "Chưa xác minh được chủ thiết bị");
    await user.click(screen.getByRole("button", { name: /Từ chối/ }));
    expect(onDecision).toHaveBeenCalledWith(false, "Chưa xác minh được chủ thiết bị");
  });

  it("approves without a note", async () => {
    const user = userEvent.setup();
    const { onDecision } = renderDetail();
    await user.click(screen.getByRole("button", { name: /Phê duyệt/ }));
    expect(onDecision).toHaveBeenCalledWith(true, "");
  });

  it("does not offer approval to the person who sent the request", () => {
    renderDetail({ currentEmployeeId: employee.employee_id });
    expect(screen.queryByRole("button", { name: /Phê duyệt/ })).toBeNull();
    expect(screen.getByText(/một người duyệt khác/)).toBeTruthy();
  });

  it("tells an employee the request is waiting for an approver", () => {
    renderDetail({ canApprove: false, currentEmployeeId: employee.employee_id });
    expect(screen.queryByRole("button", { name: /Từ chối/ })).toBeNull();
    expect(screen.getByText(/Security Approver/)).toBeTruthy();
  });

  it("offers a retry for a failed case", async () => {
    const user = userEvent.setup();
    const { onRetry } = renderDetail({
      item: makeCase({ status: "failed", final_response: "Hành động đã được thực thi nhưng bước cuối bị lỗi." }),
    });
    expect(screen.getByRole("alert")).toHaveTextContent(/bước cuối bị lỗi/);
    await user.click(screen.getByRole("button", { name: /Chạy lại/ }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("shows a running workflow and copes with a case that has no classification yet", () => {
    renderDetail({
      item: makeCase({ status: "processing", category: null, urgency: null, confidence: null, trace: [], action_plan: [], interrupt_payload: null }),
    });
    expect(screen.getByRole("status")).toHaveTextContent(/Workflow đang chạy/);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("falls back to the plan when the approval payload has no action list", () => {
    renderDetail({ item: makeCase({ interrupt_payload: { title: "Cần duyệt" } }) });
    expect(screen.getAllByText("Khóa thiết bị").length).toBeGreaterThan(0);
  });
});
