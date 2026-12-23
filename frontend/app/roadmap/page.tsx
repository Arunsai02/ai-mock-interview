"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { api, getToken, type Roadmap } from "@/lib/api";

export default function RoadmapPage() {
  const router = useRouter();
  const [duration, setDuration] = useState(7);
  const [roadmap, setRoadmap] = useState<Roadmap | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (days: number) => {
    setLoading(true);
    try {
      setRoadmap(await api.currentRoadmap(days));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load roadmap");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    load(duration);
  }, [router, duration, load]);

  async function generate() {
    setGenerating(true);
    setError(null);
    try {
      setRoadmap(await api.generateRoadmap(duration));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate roadmap");
    } finally {
      setGenerating(false);
    }
  }

  async function toggleTask(taskId: number, completed: boolean) {
    try {
      setRoadmap(await api.updateRoadmapTask(taskId, completed));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task");
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold tracking-tight">Learning roadmap</h1>
        <p className="mt-1 text-sm text-slate-500">
          A daily plan built from your weak topics and scores. Regenerate
          after new interviews to update recommendations.
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          {[7, 30].map((days) => (
            <button
              key={days}
              onClick={() => setDuration(days)}
              className={`rounded-md px-4 py-2 text-sm font-medium ${
                duration === days
                  ? "bg-slate-900 text-white"
                  : "border border-slate-300 hover:bg-slate-100"
              }`}
            >
              {days}-day plan
            </button>
          ))}
          <button
            onClick={generate}
            disabled={generating}
            className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            {generating
              ? "Generating…"
              : roadmap
                ? "Regenerate from latest results"
                : "Generate roadmap"}
          </button>
        </div>
        {error && (
          <p className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
        )}
      </div>

      {loading ? (
        <p className="text-slate-500">Loading roadmap…</p>
      ) : !roadmap ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-500">
          No {duration}-day roadmap yet. Generate one — it uses your past
          interview weak topics (or core SDE topics if you have none yet).
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <p className="text-sm text-slate-600">{roadmap.summary}</p>
          {roadmap.weak_topics.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {roadmap.weak_topics.slice(0, 6).map((item) => (
                <span key={item.topic} className="rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-900">
                  {item.topic}
                  {item.average_score !== null && ` · avg ${item.average_score}/10`}
                </span>
              ))}
            </div>
          )}
          <div className="mt-4">
            <div className="flex justify-between text-sm">
              <span className="font-medium">Progress</span>
              <span>{roadmap.completion_percent}% complete</span>
            </div>
            <div className="mt-1 h-2.5 rounded-full bg-slate-100">
              <div
                className="h-2.5 rounded-full bg-emerald-500 transition-all"
                style={{ width: `${roadmap.completion_percent}%` }}
              />
            </div>
          </div>

          <ol className="mt-6 space-y-3">
            {roadmap.tasks.map((task) => (
              <li
                key={task.id}
                className={`rounded-lg border p-4 ${
                  task.completed ? "border-emerald-200 bg-emerald-50" : "border-slate-200"
                }`}
              >
                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    checked={task.completed}
                    onChange={(e) => toggleTask(task.id, e.target.checked)}
                    className="mt-1 h-4 w-4"
                  />
                  <span>
                    <span className={`font-medium ${task.completed ? "line-through" : ""}`}>
                      Day {task.day_number}: {task.title}
                    </span>
                    <span className="mt-1 block text-sm text-slate-600">{task.description}</span>
                    {task.practice && (
                      <span className="mt-1 block text-sm text-slate-500">
                        Practice: {task.practice}
                      </span>
                    )}
                  </span>
                </label>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
