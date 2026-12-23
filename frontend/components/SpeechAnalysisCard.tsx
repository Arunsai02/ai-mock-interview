"use client";

// Advanced Speech Analysis display (ROADMAP Phase 4), shown alongside
// the AI answer evaluation on the interview page.
import type { SpeechAnalysis } from "@/lib/api";

export default function SpeechAnalysisCard({
  analysis,
}: {
  analysis: SpeechAnalysis;
}) {
  const metrics = analysis.metrics;
  const fillers = Object.entries(metrics.filler_words)
    .map(([word, count]) => `${word} ×${count}`)
    .join(", ");

  return (
    <section
      aria-label="Speech analysis"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <h3 className="font-semibold">
        Speech &amp; communication{" "}
        <span className="text-sm font-normal text-slate-500">
          (clarity {metrics.clarity_score}/10 · {analysis.source})
        </span>
      </h3>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-slate-500">Pace</dt>
          <dd className="font-medium">
            {metrics.words_per_minute !== null
              ? `${metrics.words_per_minute} WPM (${metrics.pace})`
              : "—"}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Filler words</dt>
          <dd className="font-medium">
            {metrics.filler_total} ({metrics.filler_rate_percent}%)
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Long pauses</dt>
          <dd className="font-medium">
            {metrics.pause_count !== null
              ? `${metrics.pause_count}${
                  metrics.longest_pause_seconds
                    ? ` (longest ${metrics.longest_pause_seconds}s)`
                    : ""
                }`
              : "—"}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Words</dt>
          <dd className="font-medium">{metrics.word_count}</dd>
        </div>
      </dl>
      {fillers && <p className="mt-2 text-sm text-slate-600">Fillers: {fillers}</p>}
      {metrics.immediate_repeats.length > 0 && (
        <p className="mt-1 text-sm text-slate-600">
          Repeated words: {[...new Set(metrics.immediate_repeats)].join(", ")}
        </p>
      )}
      {analysis.suggestions.length > 0 && (
        <ul className="mt-3 list-inside list-disc space-y-1 text-sm text-slate-700">
          {analysis.suggestions.map((suggestion) => (
            <li key={suggestion}>{suggestion}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
