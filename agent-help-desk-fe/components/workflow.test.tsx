import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Workflow } from "./workflow";

describe("Workflow", () => {
  it("shows the approval gate only on paths that need it", () => {
    const { rerender } = render(<Workflow trace={["classify_request"]} />);
    expect(screen.queryByText("Phê duyệt")).toBeNull();
    rerender(<Workflow trace={["classify_request"]} approvalRequired />);
    expect(screen.getByText("Phê duyệt")).toBeTruthy();
  });

  it("marks the step after the last finished one as current", () => {
    render(<Workflow trace={["classify_request", "retrieve_policy"]} />);
    const current = screen.getByRole("listitem", { current: "step" });
    expect(current).toHaveTextContent("Lập kế hoạch");
  });

  it("marks the first step as current while a new case is running", () => {
    render(<Workflow trace={[]} running />);
    expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Phân loại");
  });

  it("has no current step once the workflow finished", () => {
    render(<Workflow trace={["classify_request", "assess_risk", "human_approval", "finalize_response"]} approvalRequired />);
    expect(screen.queryByRole("listitem", { current: "step" })).toBeNull();
  });
});
