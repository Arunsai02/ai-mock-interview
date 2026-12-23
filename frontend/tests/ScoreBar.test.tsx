import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import ScoreBar from "@/components/ScoreBar";

function fillBar(container: HTMLElement): HTMLElement {
  const bar = container.querySelector<HTMLElement>('div[style*="width"]');
  if (!bar) throw new Error("score bar fill not found");
  return bar;
}

describe("ScoreBar", () => {
  it("renders the label and score out of 10", () => {
    render(<ScoreBar label="correctness" score={8.5} />);
    expect(screen.getByText("correctness")).toBeInTheDocument();
    expect(screen.getByText("8.5 / 10")).toBeInTheDocument();
  });

  it("sets the fill width proportional to the score", () => {
    const { container } = render(<ScoreBar label="depth" score={6} />);
    expect(fillBar(container).style.width).toBe("60%");
  });

  it("uses emerald for scores >= 7", () => {
    const { container } = render(<ScoreBar label="clarity" score={7} />);
    expect(fillBar(container).className).toContain("bg-emerald-500");
  });

  it("uses amber for scores from 5 to below 7", () => {
    const { container } = render(<ScoreBar label="clarity" score={5.5} />);
    expect(fillBar(container).className).toContain("bg-amber-500");
  });

  it("uses red for scores below 5", () => {
    const { container } = render(<ScoreBar label="examples" score={3.2} />);
    expect(fillBar(container).className).toContain("bg-red-500");
  });

  it("clamps width to 100% for scores above 10", () => {
    const { container } = render(<ScoreBar label="depth" score={12} />);
    expect(fillBar(container).style.width).toBe("100%");
  });

  it("clamps width to 0% for negative scores", () => {
    const { container } = render(<ScoreBar label="depth" score={-2} />);
    expect(fillBar(container).style.width).toBe("0%");
  });
});
