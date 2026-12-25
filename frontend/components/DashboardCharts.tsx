"use client";

// Recharts dashboard charts (TODO step 3): score trend + per-topic averages.

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { Dashboard } from "@/lib/api";

function barColor(score: number): string {
  if (score >= 7) return "#059669"; // emerald-600
  if (score >= 5) return "#d97706"; // amber-600
  return "#dc2626"; // red-600
}

export default function DashboardCharts({ dashboard }: { dashboard: Dashboard }) {
  const trend = dashboard.recent_scores.map((entry, index) => ({
    label: `#${index + 1}`,
    date: new Date(entry.created_at).toLocaleDateString(),
    role: entry.role,
    score: entry.overall_score ?? 0,
  }));
  const topics = dashboard.topic_averages.map((entry) => ({
    topic: entry.topic,
    score: entry.average_score,
    answers: entry.answers,
  }));

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold">Score over time</h2>
        <p className="text-sm text-slate-500">
          Overall score for your recent completed interviews.
        </p>
        {trend.length === 0 ? (
          <div className="flex h-64 items-center justify-center text-center text-sm text-slate-500">
            Complete an interview and your score trend will appear here.
          </div>
        ) : (
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trend} margin={{ top: 8, right: 16, bottom: 0, left: -16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 10]} tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value) => [`${Number(value ?? 0).toFixed(1)} / 10`, "Score"]}
                  labelFormatter={(_, payload) =>
                    payload?.[0]
                      ? `${payload[0].payload.role} · ${payload[0].payload.date}`
                      : ""
                  }
                />
                <Line
                  type="monotone"
                  dataKey="score"
                  stroke="#4f46e5"
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: "#4f46e5" }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold">Average score by topic</h2>
        <p className="text-sm text-slate-500">
          Where you are strong, and where to revise next.
        </p>
        {topics.length === 0 ? (
          <div className="flex h-64 items-center justify-center text-center text-sm text-slate-500">
            Answer some questions and per-topic averages will appear here.
          </div>
        ) : (
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topics} margin={{ top: 8, right: 16, bottom: 0, left: -16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="topic" tick={{ fontSize: 12 }} interval={0} angle={-15} textAnchor="end" height={50} />
                <YAxis domain={[0, 10]} tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value, _name, item) => [
                    `${Number(value ?? 0).toFixed(1)} / 10 (${item.payload.answers} answers)`,
                    "Average",
                  ]}
                />
                <Bar dataKey="score" radius={[6, 6, 0, 0]}>
                  {topics.map((entry) => (
                    <Cell key={entry.topic} fill={barColor(entry.score)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>
    </div>
  );
}
