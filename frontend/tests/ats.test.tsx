import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getToken: vi.fn(() => "token"),
  me: vi.fn(),
  listAtsAnalyses: vi.fn(),
  analyzeResume: vi.fn(),
  analyzeResumeUpload: vi.fn(),
  downloadAtsReport: vi.fn(),
}));

const routerMock = { push: mocks.push };
vi.mock("next/navigation", () => ({ useRouter: () => routerMock }));
vi.mock("@/lib/api", () => ({
  getToken: mocks.getToken,
  api: {
    me: mocks.me,
    listAtsAnalyses: mocks.listAtsAnalyses,
    analyzeResume: mocks.analyzeResume,
    analyzeResumeUpload: mocks.analyzeResumeUpload,
    downloadAtsReport: mocks.downloadAtsReport,
  },
}));

import AtsPage from "@/app/ats/page";

describe("ATS page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("analyzes pasted resume against a JD and shows results", async () => {
    mocks.me.mockResolvedValue({ id: 1, name: "Arun", email: "a@b.c", has_resume: false });
    mocks.listAtsAnalyses.mockResolvedValue([]);
    mocks.analyzeResume.mockResolvedValue({
      id: 5,
      resume_source: "pasted",
      extracted: {
        skills: ["Java", "React"],
        education: [], experience: [], projects: [],
        sections_present: ["skills"], missing_sections: ["projects"],
        weak_bullets: [{ bullet: "Worked on stuff", weak_phrase: "worked on", suggestion: "Built" }],
        vague_bullets: [],
        contact: { email: true, phone: false, links: [] },
        word_count: 300,
      },
      ats_score: 72.5,
      jd_results: [{
        title: "Java role", score: 68, matched_skills: ["Java"],
        missing_skills: ["Spring Boot"], keyword_coverage: 60,
        missing_keywords: ["docker"], similarity: 55,
      }],
      suggestions: ["Add missing section(s): projects."],
      improved_bullets: [{ original: "Worked on stuff", improved: "Built stuff" }],
      source: "heuristic",
      created_at: "2026-12-23T00:00:00Z",
    });
    const user = userEvent.setup();
    render(<AtsPage />);

    await user.type(screen.getByLabelText(/resume text/i), "Java React resume");
    await user.type(screen.getByLabelText(/job description 1 text/i), "Java Spring Boot");
    await user.click(screen.getByRole("button", { name: /analyze resume/i }));

    expect(await screen.findByText(/ATS score: 72.5\/100/)).toBeInTheDocument();
    expect(screen.getByText(/Java role: 68\/100 match/)).toBeInTheDocument();
    expect(screen.getByText("Spring Boot")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /download pdf report/i })).toBeInTheDocument();
  });
});
