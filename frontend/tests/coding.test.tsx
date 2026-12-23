import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getToken: vi.fn(() => "token"),
  createCodingSession: vi.fn(),
  listCodingSessions: vi.fn(),
  getCodingSession: vi.fn(),
  revealCodingHint: vi.fn(),
  runCode: vi.fn(),
  submitCode: vi.fn(),
}));

const routerMock = { push: mocks.push };
vi.mock("next/navigation", () => ({
  useRouter: () => routerMock,
  useParams: () => ({ id: "7" }),
}));

vi.mock("@/lib/api", () => ({
  getToken: mocks.getToken,
  api: {
    createCodingSession: mocks.createCodingSession,
    listCodingSessions: mocks.listCodingSessions,
    getCodingSession: mocks.getCodingSession,
    revealCodingHint: mocks.revealCodingHint,
    runCode: mocks.runCode,
    submitCode: mocks.submitCode,
  },
}));

// Monaco cannot run in jsdom; replace with a plain textarea.
vi.mock("@/components/CodeEditor", () => ({
  default: ({
    value,
    onChange,
    language,
  }: {
    value: string;
    onChange: (value: string) => void;
    language: string;
  }) => (
    <textarea
      aria-label={`code editor ${language}`}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    />
  ),
}));

import CodingPage from "@/app/coding/page";
import CodingSessionPage from "@/app/coding/[id]/page";

const detail = {
  id: 7,
  role: "Java Developer",
  skills: ["Arrays"],
  language: "java",
  difficulty: "easy",
  status: "in_progress",
  title: "Sum of Array",
  topic: "Arrays",
  hints_revealed: 0,
  best_passed: null,
  best_total: null,
  attempt_count: 0,
  created_at: "2026-12-23T00:00:00Z",
  completed_at: null,
  question: {
    id: 1,
    title: "Sum of Array",
    topic: "Arrays",
    description: "Read n then n integers. Print their sum.",
    examples: [{ input: "5\n1 2 3 4 5", output: "15", explanation: "" }],
    constraints: ["n <= 10^5"],
    starter_code: {
      java: "// java starter",
      python: "# python starter",
      javascript: "// js starter",
      cpp: "// cpp starter",
    },
    test_cases: [{ stdin: "5\n1 2 3 4 5", expected_stdout: "15" }],
    total_hints: 3,
    expected_time_complexity: "O(n)",
    expected_space_complexity: "O(1)",
    source: "mock",
  },
  revealed_hints: [],
  attempts: [],
};

describe("Coding setup page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("creates a session and navigates to it, showing history", async () => {
    mocks.listCodingSessions.mockResolvedValue([
      { ...detail, question: undefined, attempts: undefined, revealed_hints: undefined },
    ]);
    mocks.createCodingSession.mockResolvedValue(detail);
    const user = userEvent.setup();
    render(<CodingPage />);

    expect(await screen.findByText("Sum of Array")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /start coding session/i }));
    await waitFor(() => expect(mocks.push).toHaveBeenCalledWith("/coding/7"));
    expect(mocks.createCodingSession).toHaveBeenCalledWith(
      expect.objectContaining({ language: "java", difficulty: "easy" }),
    );
  });
});

describe("Coding session page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("shows problem, switches language starter code, reveals hint", async () => {
    mocks.getCodingSession.mockResolvedValue(detail);
    mocks.revealCodingHint.mockResolvedValue({
      hint: "Read all integers first.",
      hints_revealed: 1,
      total_hints: 3,
      has_more: true,
    });
    const user = userEvent.setup();
    render(<CodingSessionPage />);

    expect(await screen.findByText("Sum of Array")).toBeInTheDocument();
    expect(screen.getByLabelText(/code editor java/i)).toHaveValue("// java starter");

    fireEvent.change(screen.getByLabelText(/^language$/i), {
      target: { value: "python" },
    });
    expect(screen.getByLabelText(/code editor python/i)).toHaveValue("# python starter");

    await user.click(screen.getByRole("button", { name: /reveal hint/i }));
    expect(await screen.findByText(/Read all integers first/)).toBeInTheDocument();
  });

  it("submits and shows per-test results plus feedback", async () => {
    mocks.getCodingSession.mockResolvedValue(detail);
    mocks.submitCode.mockResolvedValue({
      id: 3,
      session_id: 7,
      kind: "submit",
      language: "java",
      code: "// java starter",
      custom_input: null,
      results: [
        {
          stdin: "5\n1 2 3 4 5",
          expected_stdout: "15",
          stdout: "15\n",
          stderr: "",
          compile_output: "",
          status: "Accepted",
          passed: true,
          time_seconds: 0.01,
          memory_kb: 1024,
        },
      ],
      passed_count: 1,
      total_count: 1,
      feedback: {
        correctness: 10,
        quality: 7,
        complexity: 8,
        strengths: ["Passed all 1 test cases."],
        gaps: [],
        complexity_note: "Expected around O(n) time.",
        source: "heuristic",
      },
      hints_used: 0,
      created_at: "2026-12-23T00:00:00Z",
    });
    const user = userEvent.setup();
    render(<CodingSessionPage />);

    await screen.findByText("Sum of Array");
    await user.click(screen.getByRole("button", { name: /^submit$/i }));
    expect(await screen.findByText(/1\/1 test cases passed/)).toBeInTheDocument();
    expect(screen.getByText(/Test 1: Passed/)).toBeInTheDocument();
    expect(screen.getByText(/heuristic, mock mode/)).toBeInTheDocument();
  });
});
