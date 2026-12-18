import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { employee } from "@/test/fixtures";
import { CaseForm } from "./case-form";

describe("CaseForm", () => {
  it("rejects a description that is too short", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<CaseForm busy={false} user={employee} onSubmit={onSubmit} />);
    await user.type(screen.getByPlaceholderText(/Mô tả sự cố/), "   VPN   ");
    await user.click(screen.getByRole("button", { name: /Gửi vào AI workflow/ }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/ít nhất 12 ký tự/);
  });

  it("sends trimmed values and clears the form once the case is created", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(true);
    render(<CaseForm busy={false} user={employee} onSubmit={onSubmit} />);
    await user.click(screen.getByRole("button", { name: /Lỗi VPN/ }));
    await user.click(screen.getByRole("button", { name: /Gửi vào AI workflow/ }));
    expect(onSubmit).toHaveBeenCalledWith({
      request: "Tôi không đăng nhập được VPN từ sáng nay và không thể truy cập hệ thống bán hàng.",
      asset_id: "LT-1024",
    });
    expect(screen.getByPlaceholderText(/Mô tả sự cố/)).toHaveValue("");
  });

  it("keeps what was typed when sending fails", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(false);
    render(<CaseForm busy={false} user={employee} onSubmit={onSubmit} />);
    await user.type(screen.getByPlaceholderText(/Mô tả sự cố/), "Máy in tầng 3 bị kẹt giấy cả buổi sáng");
    await user.click(screen.getByRole("button", { name: /Gửi vào AI workflow/ }));
    expect(onSubmit).toHaveBeenCalledWith({ request: "Máy in tầng 3 bị kẹt giấy cả buổi sáng", asset_id: null });
    expect(screen.getByPlaceholderText(/Mô tả sự cố/)).toHaveValue("Máy in tầng 3 bị kẹt giấy cả buổi sáng");
  });
});
