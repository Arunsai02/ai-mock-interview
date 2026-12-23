import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getToken: vi.fn(() => "token"),
  listQuestionBank: vi.fn(),
  searchQuestionBank: vi.fn(),
  generateGroundedQuestions: vi.fn(),
  addBankQuestion: vi.fn(),
}));

const routerMock = { push: mocks.push };
vi.mock("next/navigation", () => ({ useRouter: () => routerMock }));
vi.mock("@/lib/api", () => ({
  getToken: mocks.getToken,
  api: {
    listQuestionBank: mocks.listQuestionBank,
    searchQuestionBank: mocks.searchQuestionBank,
    generateGroundedQuestions: mocks.generateGroundedQuestions,
    addBankQuestion: mocks.addBankQuestion,
  },
}));

import QuestionBankPage from "@/app/question-bank/page";

const question = {
  id: 1, category: "Technical", topic: "Java",
  question_text: "How does HashMap work internally?",
  answer_outline: "Buckets and equals().", explanation: "",
  expected_keywords: ["hash"], difficulty: "medium",
  skill_tags: ["Java"], source: "seed", similarity: 0.82,
};

describe("Question bank page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("lists, searches semantically and generates a grounded set", async () => {
    mocks.listQuestionBank.mockResolvedValue([question]);
    mocks.searchQuestionBank.mockResolvedValue([question]);
    mocks.generateGroundedQuestions.mockResolvedValue({
      questions: [{
        question_text: "Explain HashMap resizing.",
        topic: "Java", category: "Technical",
        expected_keywords: [], ideal_answer_outline: "",
      }],
      retrieved: [question],
      source: "retrieved",
    });
    const user = userEvent.setup();
    render(<QuestionBankPage />);

    expect(await screen.findByText(/How does HashMap work/)).toBeInTheDocument();
    await user.type(screen.getByLabelText(/search questions/i), "hashmap buckets");
    await user.click(screen.getByRole("button", { name: /^search$/i }));
    expect(await screen.findByText(/similarity 82%/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /generate grounded set/i }));
    expect(await screen.findByText(/Explain HashMap resizing/)).toBeInTheDocument();
  });
});
