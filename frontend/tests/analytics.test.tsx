import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  getToken: vi.fn(() => "token"),
  analytics: vi.fn(),
  downloadAnalyticsReport: vi.fn(),
}));

const routerMock = { push: mocks.push };
vi.mock("next/navigation", () => ({ useRouter: () => routerMock }));
vi.mock("@/lib/api", () => ({
  getToken: mocks.getToken,
  api: {
    analytics: mocks.analytics,
    downloadAnalyticsReport: mocks.downloadAnalyticsReport,
  },
}));
// Recharts needs real layout; stub it in jsdom.
vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  LineChart: () => <div>line chart</div>,
  BarChart: () => <div>bar chart</div>,
  Line: () => null, Bar: () => null, CartesianGrid: () => null,
  XAxis: () => null, YAxis: () => null, Tooltip: () => null,
}));

import AnalyticsPage from "@/app/analytics/page";

const data = {
  window_days: 30,
  total_sessions: 2,
  completed_sessions: 2,
  average_score: 6.5,
  best_score: 8,
  improvement_first_to_latest: 3,
  latest_vs_previous: {
    latest: { session_id: 2, role: "Java Developer", overall_score: 8, created_at: "" },
    previous: { session_id: 1, role: "Java Developer", overall_score: 5, created_at: "" },
    score_delta: 3,
  },
  score_series: [{ session_id: 1, role: "Java", overall_score: 5, date: "2026-12-01" }],
  skill_performance: [{ topic: "Java", average_score: 6.5, answers: 2 }],
  repeated_weak_topics: [{ topic: "Java", count: 1 }],
  dimension_averages: { correctness: 6, depth: 6, clarity: 7, examples: 5 },
  coding: {
    sessions: 1, completed_sessions: 1, submissions: 2,
    average_pass_rate_percent: 75, by_topic: [], hints_used: 1,
  },
  communication: {
    analyses: 1, average_clarity: 7, average_wpm: 140,
    average_filler_rate_percent: 2,
  },
};

describe("Analytics page", () => {
  beforeEach(() => vi.clearAllMocks());

  it("shows comparison, coding and communication, switches window", async () => {
    mocks.analytics.mockResolvedValue(data);
    const user = userEvent.setup();
    render(<AnalyticsPage />);

    expect(await screen.findByText(/Latest vs previous/)).toBeInTheDocument();
    expect(screen.getByText(/Average pass rate: 75%/)).toBeInTheDocument();
    expect(screen.getByText(/Average clarity: 7\/10/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /90 days/i }));
    expect(mocks.analytics).toHaveBeenCalledWith(90);
  });
});
