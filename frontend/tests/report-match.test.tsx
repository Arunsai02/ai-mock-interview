import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Report page resume-JD match section (TODO step 6): shown with score +
// skill chips when match data exists, hidden when it does not.
const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getSession: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mocks.push }),
  useParams: () => ({ id: "7" }),
}));

vi.mock("@/lib/api", () => ({
  api: { getSession: mocks.getSession, submitAnswer: vi.fn() },
  getToken: () => "test-token",
}));

import InterviewPage from "@/app/interview/[id]/page";
import type { SessionDetail } from "@/lib/api";

function completedSession(overrides: Partial<SessionDetail> = {}): SessionDetail {
  return {
    id: 7,
    role: "Java Developer",
    topics: ["Java"],
    difficulty: "medium",
    status: "completed",
    overall_score: 7.5,
    total_questions: 1,
    answered_questions: 1,
    created_at: "2026-12-23T10:00:00Z",
    completed_at: "2026-12-23T10:05:00Z",
    match_score: null,
    matched_skills: [],
    missing_skills: [],
    job_description: null,
    questions: [
      {
        id: 1,
        question_text: "Explain HashMap collisions",
        topic: "Java",
        order_index: 0,
        is_follow_up: false,
        answer: {
          id: 1,
          answer_text: "Buckets plus equals, for example in my project.",
          correctness: 8,
          depth: 7,
          clarity: 8,
          examples: 7,
          average_score: 7.5,
          strengths: ["Clear"],
          gaps: [],
          weak_topics: [],
          ideal_answer_outline: "Buckets, linked list/tree, equals().",
        },
      },
    ],
    current_question: null,
    weak_topics: [],
    ...overrides,
  };
}

describe("Interview report resume-JD match", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders match score and matched/missing skill chips when present", async () => {
    mocks.getSession.mockResolvedValue(
      completedSession({
        match_score: 72.4,
        matched_skills: ["Java", "Spring Boot", "PostgreSQL"],
        missing_skills: ["Docker", "Kubernetes"],
        job_description: "Java, Spring Boot, Docker, Kubernetes, PostgreSQL",
      }),
    );
    render(<InterviewPage />);

    expect(await screen.findByText("Resume–JD match")).toBeInTheDocument();
    expect(screen.getByText("72%")).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: /resume match score/i }),
    ).toHaveAttribute("aria-valuenow", "72");
    expect(screen.getByText("Matched skills")).toBeInTheDocument();
    expect(screen.getByText("Spring Boot")).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
    expect(screen.getByText("Missing skills to learn")).toBeInTheDocument();
    expect(screen.getByText("Docker")).toBeInTheDocument();
    expect(screen.getByText("Kubernetes")).toBeInTheDocument();
  });

  it("hides the match section when there is no match data", async () => {
    mocks.getSession.mockResolvedValue(completedSession());
    render(<InterviewPage />);

    // Report itself renders (overall score), but no match section.
    expect(await screen.findByText("Overall score")).toBeInTheDocument();
    expect(screen.queryByText("Resume–JD match")).not.toBeInTheDocument();
    expect(screen.queryByText("Matched skills")).not.toBeInTheDocument();
    expect(screen.queryByText("Missing skills to learn")).not.toBeInTheDocument();
  });
});
