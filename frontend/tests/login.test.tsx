import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Mock the router and the API module — no real backend in frontend tests.
const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  login: vi.fn(),
  demoLogin: vi.fn(),
  saveAuth: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

vi.mock("@/lib/api", () => ({
  api: { login: mocks.login, demoLogin: mocks.demoLogin },
  saveAuth: mocks.saveAuth,
}));

import LoginPage from "@/app/login/page";

const AUTH = {
  access_token: "test-token",
  token_type: "bearer",
  user: { id: 1, name: "Arun", email: "arun@example.com", has_resume: false },
};

describe("LoginPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("logs in with email/password, saves auth and goes to the dashboard", async () => {
    mocks.login.mockResolvedValue(AUTH);
    const user = userEvent.setup();
    render(<LoginPage />);

    await user.type(screen.getByLabelText(/email/i), "arun@example.com");
    await user.type(screen.getByLabelText(/password/i), "secret123");
    await user.click(screen.getByRole("button", { name: /^log in$/i }));

    expect(mocks.login).toHaveBeenCalledWith("arun@example.com", "secret123");
    expect(mocks.saveAuth).toHaveBeenCalledWith(AUTH);
    expect(mocks.push).toHaveBeenCalledWith("/dashboard");
  });

  it("shows the backend error and stays on the page when login fails", async () => {
    mocks.login.mockRejectedValue(new Error("Invalid email or password"));
    const user = userEvent.setup();
    render(<LoginPage />);

    await user.type(screen.getByLabelText(/email/i), "arun@example.com");
    await user.type(screen.getByLabelText(/password/i), "wrong-password");
    await user.click(screen.getByRole("button", { name: /^log in$/i }));

    expect(
      await screen.findByText("Invalid email or password"),
    ).toBeInTheDocument();
    expect(mocks.saveAuth).not.toHaveBeenCalled();
    expect(mocks.push).not.toHaveBeenCalled();
  });

  it("one-click demo login calls demoLogin and goes to the dashboard", async () => {
    mocks.demoLogin.mockResolvedValue(AUTH);
    const user = userEvent.setup();
    render(<LoginPage />);

    await user.click(
      screen.getByRole("button", { name: /one-click demo login/i }),
    );

    expect(mocks.demoLogin).toHaveBeenCalledTimes(1);
    expect(mocks.saveAuth).toHaveBeenCalledWith(AUTH);
    expect(mocks.push).toHaveBeenCalledWith("/dashboard");
  });
});
