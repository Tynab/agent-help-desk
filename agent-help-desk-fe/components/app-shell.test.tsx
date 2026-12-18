import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, TOKEN_KEY } from "@/lib/api";
import { employee } from "@/test/fixtures";
import { AppShell } from "./app-shell";

vi.mock("./service-desk", () => ({ ServiceDesk: ({ user }: { user: { full_name: string } }) => <p>Desk for {user.full_name}</p> }));
vi.mock("./auth-screen", () => ({ AuthScreen: () => <p>Sign-in screen</p> }));

afterEach(() => vi.restoreAllMocks());

describe("AppShell", () => {
  it("shows the sign-in screen when there is no saved session", async () => {
    render(<AppShell />);
    expect(await screen.findByText("Sign-in screen")).toBeInTheDocument();
  });

  it("restores a saved session", async () => {
    window.localStorage.setItem(TOKEN_KEY, "token");
    vi.spyOn(api, "me").mockResolvedValue(employee);
    render(<AppShell />);
    expect(await screen.findByText(`Desk for ${employee.full_name}`)).toBeInTheDocument();
  });

  it("drops the token only when the backend rejects it", async () => {
    window.localStorage.setItem(TOKEN_KEY, "expired");
    vi.spyOn(api, "me").mockRejectedValue(new ApiError("Unauthorized", 401));
    render(<AppShell />);
    expect(await screen.findByText("Sign-in screen")).toBeInTheDocument();
    expect(window.localStorage.getItem(TOKEN_KEY)).toBeNull();
  });

  it("keeps the session and offers a retry when the backend is unreachable", async () => {
    window.localStorage.setItem(TOKEN_KEY, "token");
    vi.spyOn(api, "me").mockRejectedValue(new ApiError("Không kết nối được tới backend.", 0));
    render(<AppShell />);
    expect(await screen.findByRole("button", { name: /Thử lại/ })).toBeInTheDocument();
    expect(window.localStorage.getItem(TOKEN_KEY)).toBe("token");
  });
});
