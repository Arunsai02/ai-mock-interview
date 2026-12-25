import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Mock the router and the auth-storage helpers from the API module.
const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getStoredUser: vi.fn(),
  clearAuth: vi.fn(),
  pathname: "/",
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mocks.push }),
  usePathname: () => mocks.pathname,
}));

vi.mock("@/lib/api", () => ({
  getStoredUser: mocks.getStoredUser,
  clearAuth: mocks.clearAuth,
}));

import Nav from "@/components/Nav";

describe("Nav", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.pathname = "/";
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

    expect(await screen.findByLabelText("Arun")).toBeInTheDocument();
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
    expect(screen.getByRole("link", { name: /voice/i })).toHaveAttribute(
      "href",
      "/voice",
    );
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

  it("shows mobile navigation and closes it after a route change", async () => {
    mocks.getStoredUser.mockReturnValue({
      id: 1,
      name: "Arun",
      email: "arun@example.com",
      has_resume: false,
    });
    const user = userEvent.setup();
    const { rerender } = render(<Nav />);

    await user.click(
      await screen.findByRole("button", { name: /open navigation menu/i }),
    );
    const menu = document.getElementById("mobile-navigation");
    if (!menu) throw new Error("Mobile navigation menu did not open");
    expect(
      within(menu).getByRole("link", { name: "Voice" }),
    ).toHaveAttribute("href", "/voice");

    mocks.pathname = "/voice";
    rerender(<Nav />);
    expect(
      await screen.findByRole("button", { name: /open navigation menu/i }),
    ).toHaveAttribute("aria-expanded", "false");
  });
});
