import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import SpeechAnalysisCard from "@/components/SpeechAnalysisCard";

describe("SpeechAnalysisCard", () => {
  it("shows pace, fillers, pauses and suggestions", () => {
    render(
      <SpeechAnalysisCard
        analysis={{
          id: 1,
          session_id: 2,
          question_id: 3,
          transcript: "Um, basically...",
          duration_seconds: 30,
          metrics: {
            word_count: 90,
            words_per_minute: 180,
            pace: "fast",
            filler_total: 6,
            filler_words: { um: 4, basically: 2 },
            filler_rate_percent: 6.7,
            pause_count: 3,
            longest_pause_seconds: 2.1,
            immediate_repeats: ["the"],
            repeated_phrases: [],
            structure_markers: ["first"],
            clarity_score: 5.5,
          },
          suggestions: ["Reduce filler words."],
          source: "heuristic",
          created_at: "2026-12-23T00:00:00Z",
        }}
      />,
    );
    expect(screen.getByText(/clarity 5.5\/10/)).toBeInTheDocument();
    expect(screen.getByText(/180 WPM \(fast\)/)).toBeInTheDocument();
    expect(screen.getByText(/um ×4/)).toBeInTheDocument();
    expect(screen.getByText(/longest 2.1s/)).toBeInTheDocument();
    expect(screen.getByText("Reduce filler words.")).toBeInTheDocument();
  });
});
