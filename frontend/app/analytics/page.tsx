"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api, getToken, type Analytics } from "@/lib/api";

const WINDOWS = [
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
  { days: 0, label: "All time" },
];

export default function AnalyticsPage() {
  const router = useRouter();
  const [days, setDays] = useState(30);
  const [data, setData] = useState<Analytics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (windowDays: number) => {
    setLoading(true);
    try {
      setData(await api.analytics(windowDays));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    load(days);
  }, [router, days, load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Analytics</h1>
          <p className="text-sm text-slate-500">
            Improvement, skill-wise performance, coding and communication.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {WINDOWS.map((window) => (
            <button
              key={window.days}
              onClick={() => setDays(window.days)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                days === window.days
                  ? "bg-slate-900 text-white"
                  : "border border-slate-300 hover:bg-slate-100"
              }`}
            >
              {window.label}
            </button>
          ))}
          <button
            onClick={() =>
              api.downloadAnalyticsReport(days).catch((err) => setError(String(err)))
            }
            className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700"
          >
            Download PDF report
          </button>
        </div>
      </div>

      {error && (
        <p className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
      )}
      {loading || !data ? (
        <p className="text-slate-500">Loading analytics…</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Completed interviews", String(data.completed_sessions)],
              ["Average score", data.average_score !== null ? `${data.average_score}/10` : "—"],
              ["Best score", data.best_score !== null ? `${data.best_score}/10` : "—"],
              [
                "Improvement",
                data.improvement_first_to_latest !== null
                  ? `${data.improvement_first_to_latest >= 0 ? "+" : ""}${data.improvement_first_to_latest}`
                  : "—",
              ],
            ].map(([label, value]) => (
              <div key={label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-sm text-slate-500">{label}</p>
                <p className="mt-1 text-3xl font-bold">{value}</p>
              </div>
            ))}
          </div>

          {data.latest_vs_previous && (
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="font-semibold">Latest vs previous</h2>
              <p className="mt-2 text-sm">
                Latest: {data.latest_vs_previous.latest.role} —{" "}
                {data.latest_vs_previous.latest.overall_score}/10
                {data.latest_vs_previous.previous && (
                  <>
                    {" "}· Previous: {data.latest_vs_previous.previous.role} —{" "}
                    {data.latest_vs_previous.previous.overall_score}/10 · Delta{" "}
                    {data.latest_vs_previous.score_delta !== null &&
                    data.latest_vs_previous.score_delta >= 0
                      ? "+"
                      : ""}
                    {data.latest_vs_previous.score_delta}
                  </>
                )}
              </p>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="font-semibold">Score improvement over time</h2>
              {data.score_series.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">Complete an interview to see your trend.</p>
              ) : (
                <div className="mt-4 h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.score_series}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 10]} />
                      <Tooltip />
                      <Line type="monotone" dataKey="overall_score" stroke="#0f172a" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="font-semibold">Skill-wise performance (weakest first)</h2>
              {data.skill_performance.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No answers yet.</p>
              ) : (
                <div className="mt-4 h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.skill_performance} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis type="number" domain={[0, 10]} />
                      <YAxis type="category" dataKey="topic" width={110} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="average_score" fill="#0f172a" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="font-semibold">Repeated weak topics</h2>
              {data.repeated_weak_topics.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">None yet.</p>
              ) : (
                <ul className="mt-2 space-y-1 text-sm">
                  {data.repeated_weak_topics.map((item) => (
                    <li key={item.topic}>{item.topic} ×{item.count}</li>
                  ))}
                </ul>
              )}
              <h3 className="mt-4 font-semibold">Dimensions</h3>
              <ul className="mt-1 space-y-1 text-sm">
                {Object.entries(data.dimension_averages).map(([name, value]) => (
                  <li key={name} className="capitalize">{name}: {value ?? "—"}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="font-semibold">Coding performance</h2>
              <ul className="mt-2 space-y-1 text-sm">
                <li>Sessions: {data.coding.sessions} ({data.coding.completed_sessions} completed)</li>
                <li>Submissions: {data.coding.submissions}</li>
                <li>
                  Average pass rate:{" "}
                  {data.coding.average_pass_rate_percent !== null
                    ? `${data.coding.average_pass_rate_percent}%`
                    : "—"}
                </li>
                <li>Hints used: {data.coding.hints_used}</li>
                {data.coding.by_topic.map((item) => (
                  <li key={item.topic}>{item.topic}: {item.average_score}/10</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="font-semibold">Communication</h2>
              <ul className="mt-2 space-y-1 text-sm">
                <li>Speech analyses: {data.communication.analyses}</li>
                <li>Average clarity: {data.communication.average_clarity ?? "—"}/10</li>
                <li>Average pace: {data.communication.average_wpm ?? "—"} WPM</li>
                <li>
                  Filler rate:{" "}
                  {data.communication.average_filler_rate_percent !== null
                    ? `${data.communication.average_filler_rate_percent}%`
                    : "—"}
                </li>
              </ul>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
