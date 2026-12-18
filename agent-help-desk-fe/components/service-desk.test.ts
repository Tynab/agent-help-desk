import { describe, expect, it } from "vitest";
import { formatCaseTime } from "./service-desk";

describe("formatCaseTime", () => {
  it("shows only the time for today's cases and adds the date for older ones", () => {
    const now = new Date(2026, 11, 18, 17, 0);
    const today = new Date(2026, 11, 18, 9, 5).toISOString();
    const older = new Date(2026, 11, 2, 9, 5).toISOString();
    expect(formatCaseTime(today, now)).not.toMatch(/12/);
    expect(formatCaseTime(older, now)).toMatch(/02\D12/);
  });
});
