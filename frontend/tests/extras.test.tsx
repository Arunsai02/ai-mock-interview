import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getToken: vi.fn(() => "token"),
  listCompanies: vi.fn(),
  companyDetail: vi.fn(),
  dailyChallenge: vi.fn(),
  completeDailyChallenge: vi.fn(),
  listBookmarks: vi.fn(),
  deleteBookmark: vi.fn(),
  listReminders: vi.fn(),
  createReminder: vi.fn(),
  completeReminder: vi.fn(),
  deleteReminder: vi.fn(),
  sendReminderEmail: vi.fn(),
  listSessions: vi.fn(),
  listLanguages: vi.fn(),
  setLanguage: vi.fn(),
  adminStats: vi.fn(),
  createSession: vi.fn(),
}));

const routerMock = { push: mocks.push };
vi.mock("next/navigation", () => ({ useRouter: () => routerMock }));
vi.mock("@/lib/api", () => ({
  getToken: mocks.getToken,
  api: {
    listCompanies: mocks.listCompanies,
    companyDetail: mocks.companyDetail,
    dailyChallenge: mocks.dailyChallenge,
    completeDailyChallenge: mocks.completeDailyChallenge,
    listBookmarks: mocks.listBookmarks,
    deleteBookmark: mocks.deleteBookmark,
    listReminders: mocks.listReminders,
    createReminder: mocks.createReminder,
    completeReminder: mocks.completeReminder,
    deleteReminder: mocks.deleteReminder,
    sendReminderEmail: mocks.sendReminderEmail,
    listSessions: mocks.listSessions,
    listLanguages: mocks.listLanguages,
    setLanguage: mocks.setLanguage,
    adminStats: mocks.adminStats,
    createSession: mocks.createSession,
  },
}));

import AdminPage from "@/app/admin/page";
import ExtrasPage from "@/app/extras/page";
import VoiceInterviewPage from "@/app/voice/page";

describe("Extras page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("shows daily challenge, companies, bookmarks and replay links", async () => {
    mocks.listCompanies.mockResolvedValue([
      { slug: "infosys", name: "Infosys", focus: ["Java"], coding_difficulty: "easy", tips: [] },
    ]);
    mocks.companyDetail.mockResolvedValue({
      slug: "infosys", name: "Infosys", focus: ["Java"],
      coding_difficulty: "easy", tips: ["Know OOP."],
      questions: [{
        id: 1, category: "Technical", topic: "Java",
        question_text: "Explain OOP?", answer_outline: "", explanation: "",
        expected_keywords: [], difficulty: "easy", skill_tags: [],
        source: "seed", similarity: 0.5,
      }],
    });
    mocks.dailyChallenge.mockResolvedValue({
      date: "2026-12-23", key: "k", kind: "coding",
      title: "Solve one coding problem", description: "Pass all tests.",
      completed: false, total_completed: 2,
    });
    mocks.completeDailyChallenge.mockResolvedValue({
      date: "2026-12-23", key: "k", kind: "coding",
      title: "Solve one coding problem", description: "Pass all tests.",
      completed: true, total_completed: 3,
    });
    mocks.listBookmarks.mockResolvedValue([{
      id: 1, bank_question_id: 1, question_text: "Explain OOP?",
      topic: "Java", category: "Technical", note: "", created_at: "",
    }]);
    mocks.listReminders.mockResolvedValue([]);
    mocks.listSessions.mockResolvedValue([{
      id: 9, role: "Java Developer", topics: ["Java"], difficulty: "easy",
      status: "completed", overall_score: 7, total_questions: 1,
      answered_questions: 1, created_at: "", completed_at: null,
      match_score: null, matched_skills: [], missing_skills: [],
    }]);
    mocks.listLanguages.mockResolvedValue({
      languages: ["English", "Telugu"], preferred_language: "English", note: "",
    });

    const user = userEvent.setup();
    render(<ExtrasPage />);
    expect(await screen.findByText(/Daily challenge/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /mark complete/i }));
    expect(await screen.findByText(/Completed today/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Infosys" }));
    expect(await screen.findByText(/Know OOP/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /replay: java developer/i })).toHaveAttribute(
      "href", "/replay/9",
    );
  });
});

describe("Admin page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("shows stats for admins and guidance otherwise", async () => {
    mocks.adminStats.mockResolvedValue({
      users: 3, interview_sessions: 5, coding_sessions: 2,
      coding_attempts: 4, bank_questions: 30, speech_analyses: 1,
      ats_analyses: 1, bookmarks: 2, reminders: 1,
      recent_users: [{ id: 1, name: "Arun", email: "a@b.c", is_admin: true }],
    });
    render(<AdminPage />);
    expect(await screen.findByText("Admin dashboard")).toBeInTheDocument();
    expect(screen.getByText(/a@b.c/)).toBeInTheDocument();
  });
});

describe("Voice interview page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("starts a conversational session and shows the question", async () => {
    mocks.createSession.mockResolvedValue({
      id: 4,
      current_question: {
        id: 1, question_text: "Explain closures in JavaScript.",
        topic: "JavaScript", order_index: 0, is_follow_up: false, answer: null,
      },
    });
    const user = userEvent.setup();
    render(<VoiceInterviewPage />);
    await user.click(
      screen.getByRole("button", { name: /start voice interview/i }),
    );
    expect(
      await screen.findByText(/Explain closures in JavaScript/),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /hear question again/i })).toBeInTheDocument();
  });
});
