import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Mock the router and the auth-storage helpers from the API module.
const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getStoredUser: vi.fn(),
  clearAuth: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

vi.mock("@/lib/api", () => ({
  getStoredUser: mocks.getStoredUser,
  clearAuth: mocks.clearAuth,
}));

import Nav from "@/components/Nav";

describe("Nav", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows Log in / Register when logged out", async () => {
    mocks.getStoredUser.mockReturnValue(null);
    render(<Nav />);

    expect(
      await screen.findByRole("link", { name: /log in/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /register/i })).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: /dashboard/i }),
    ).not.toBeInTheDocument();
  });

  it("shows Dashboard, New interview and the user name when logged in", async () => {
    mocks.getStoredUser.mockReturnValue({
      id: 1,
      name: "Arun",
      email: "arun@example.com",
      has_resume: true,
    });
    render(<Nav />);

    expect(await screen.findByText("Arun")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /dashboard/i })).toHaveAttribute(
      "href",
      "/dashboard",
    );
    expect(
      screen.getByRole("link", { name: /new interview/i }),
    ).toHaveAttribute("href", "/interview/new");
    expect(
      screen.queryByRole("link", { name: /register/i }),
    ).not.toBeInTheDocument();
  });

  it("logging out clears auth and goes home", async () => {
    mocks.getStoredUser.mockReturnValue({
      id: 1,
      name: "Arun",
      email: "arun@example.com",
      has_resume: false,
    });
    const user = userEvent.setup();
    render(<Nav />);

    await user.click(
      await screen.findByRole("button", { name: /log out/i }),
    );

    expect(mocks.clearAuth).toHaveBeenCalledTimes(1);
    expect(mocks.push).toHaveBeenCalledWith("/");
  });
});
