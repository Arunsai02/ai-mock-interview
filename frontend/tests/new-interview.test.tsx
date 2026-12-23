import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Mock the router and the API module — no real backend in frontend tests.
const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  me: vi.fn(),
  createSession: vi.fn(),
  uploadResume: vi.fn(),
  getToken: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

vi.mock("@/lib/api", () => ({
  api: {
    me: mocks.me,
    createSession: mocks.createSession,
    uploadResume: mocks.uploadResume,
  },
  getToken: mocks.getToken,
}));

import NewInterviewPage from "@/app/interview/new/page";

describe("NewInterviewPage topic handling", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.getToken.mockReturnValue("test-token");
    mocks.me.mockResolvedValue({
      id: 1,
      name: "Arun",
      email: "arun@example.com",
      has_resume: false,
    });
  });

  it("starts with default topics and appends a suggested topic on chip click", async () => {
    const user = userEvent.setup();
    render(<NewInterviewPage />);

    const topics = screen.getByLabelText(/topics/i);
    expect(topics).toHaveValue("Java, Spring Boot, SQL");

    await user.click(screen.getByRole("button", { name: "+ React" }));
    expect(topics).toHaveValue("Java, Spring Boot, SQL, React");
  });

  it("does not add a topic that is already present (case-insensitive)", async () => {
    const user = userEvent.setup();
    render(<NewInterviewPage />);

    const topics = screen.getByLabelText(/topics/i);
    await user.clear(topics);
    await user.type(topics, "java, SQL");
    await user.click(screen.getByRole("button", { name: "+ Java" }));

    expect(topics).toHaveValue("java, SQL");
  });

  it("submits trimmed topics as an array and navigates to the session", async () => {
    mocks.createSession.mockResolvedValue({ id: 42 });
    const user = userEvent.setup();
    render(<NewInterviewPage />);

    const topics = screen.getByLabelText(/topics/i);
    await user.clear(topics);
    await user.type(topics, " Java ,  React ,, SQL ");
    await user.click(
      screen.getByRole("button", { name: /start interview/i }),
    );

    await waitFor(() => expect(mocks.createSession).toHaveBeenCalledTimes(1));
    expect(mocks.createSession).toHaveBeenCalledWith({
      role: "Java Developer",
      topics: ["Java", "React", "SQL"],
      difficulty: "medium",
      job_description: undefined,
      num_questions: 5,
      language: "English",
    });
    expect(mocks.push).toHaveBeenCalledWith("/interview/42");
  });

  it("shows an error and does not navigate when creation fails", async () => {
    mocks.createSession.mockRejectedValue(
      new Error("Daily session limit reached"),
    );
    const user = userEvent.setup();
    render(<NewInterviewPage />);

    await user.click(
      screen.getByRole("button", { name: /start interview/i }),
    );

    expect(
      await screen.findByText("Daily session limit reached"),
    ).toBeInTheDocument();
    expect(mocks.push).not.toHaveBeenCalledWith(
      expect.stringContaining("/interview/"),
    );
  });

  it("redirects to /login when there is no auth token", async () => {
    mocks.getToken.mockReturnValue(null);
    render(<NewInterviewPage />);

    await waitFor(() => expect(mocks.push).toHaveBeenCalledWith("/login"));
    expect(mocks.me).not.toHaveBeenCalled();
  });
});
