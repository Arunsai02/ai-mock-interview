import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getToken: vi.fn(() => "token"),
  currentRoadmap: vi.fn(),
  generateRoadmap: vi.fn(),
  updateRoadmapTask: vi.fn(),
}));

const routerMock = { push: mocks.push };
vi.mock("next/navigation", () => ({ useRouter: () => routerMock }));
vi.mock("@/lib/api", () => ({
  getToken: mocks.getToken,
  api: {
    currentRoadmap: mocks.currentRoadmap,
    generateRoadmap: mocks.generateRoadmap,
    updateRoadmapTask: mocks.updateRoadmapTask,
  },
}));

import RoadmapPage from "@/app/roadmap/page";

const roadmap = {
  id: 1,
  duration_days: 7,
  weak_topics: [{ topic: "Java", average_score: 4.5, signals: 2 }],
  summary: "7-day plan focused on: Java.",
  source: "heuristic",
  based_on_sessions: 2,
  completion_percent: 0,
  tasks: [
    {
      id: 11, day_number: 1, title: "Revise core concepts: Java",
      description: "Notes.", topic: "Java", practice: "3 questions.",
      completed: false, completed_at: null,
    },
  ],
  created_at: "2026-12-23T00:00:00Z",
  updated_at: null,
};

describe("Roadmap page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("generates a roadmap when none exists", async () => {
    mocks.currentRoadmap.mockResolvedValue(null);
    mocks.generateRoadmap.mockResolvedValue(roadmap);
    const user = userEvent.setup();
    render(<RoadmapPage />);

    await user.click(await screen.findByRole("button", { name: /generate roadmap/i }));
    expect(await screen.findByText(/Revise core concepts: Java/)).toBeInTheDocument();
    expect(screen.getByText(/0% complete/)).toBeInTheDocument();
    expect(mocks.generateRoadmap).toHaveBeenCalledWith(7);
  });

  it("marks a task complete and updates progress", async () => {
    mocks.currentRoadmap.mockResolvedValue(roadmap);
    mocks.updateRoadmapTask.mockResolvedValue({
      ...roadmap,
      completion_percent: 100,
      tasks: [{ ...roadmap.tasks[0], completed: true }],
    });
    const user = userEvent.setup();
    render(<RoadmapPage />);

    const checkbox = await screen.findByRole("checkbox");
    await user.click(checkbox);
    await waitFor(() =>
      expect(mocks.updateRoadmapTask).toHaveBeenCalledWith(11, true),
    );
    expect(await screen.findByText(/100% complete/)).toBeInTheDocument();
  });
});
