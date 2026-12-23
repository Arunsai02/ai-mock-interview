"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import DashboardCharts from "@/components/DashboardCharts";
import {
  api,
  getStoredUser,
  getToken,
  type Dashboard,
  type SessionSummary,
} from "@/lib/api";

function DashboardSkeleton() {
  return (
    <div className="animate-pulse space-y-6" aria-label="Loading dashboard">
      <div className="h-9 w-56 rounded-md bg-slate-200" />
      <div className="grid gap-4 sm:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-28 rounded-xl bg-slate-200" />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="h-80 rounded-xl bg-slate-200" />
        <div className="h-80 rounded-xl bg-slate-200" />
      </div>
      <div className="h-40 rounded-xl bg-slate-200" />
    </div>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    Promise.all([api.dashboard(), api.listSessions()])
      .then(([dash, list]) => {
        setDashboard(dash);
        setSessions(list);
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load dashboard"),
      )
      .finally(() => setLoading(false));
  }, [router]);

  const user = getStoredUser();

  if (loading) return <DashboardSkeleton />;
  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-red-700">
        <p className="font-semibold">Could not load your dashboard</p>
        <p className="mt-1 text-sm">{error} — is the backend running on port 8000?</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            {user ? `Hi, ${user.name.split(" ")[0]}` : "Dashboard"}
          </h1>
          <p className="mt-1 text-slate-500">
            Track your interview readiness and weak topics over time.
          </p>
        </div>
        <Link
          href="/interview/new"
          className="rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white shadow-sm transition hover:bg-slate-700"
        >
          Start new interview
        </Link>
      </div>

      {dashboard && (
        <div className="grid gap-4 sm:grid-cols-3">
          {[
            ["Total interviews", String(dashboard.total_sessions)],
            ["Completed", String(dashboard.completed_sessions)],
            [
              "Average score",
              dashboard.average_score !== null
                ? `${dashboard.average_score.toFixed(1)} / 10`
                : "—",
            ],
          ].map(([label, value]) => (
            <div
              key={label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <p className="text-sm font-medium text-slate-500">{label}</p>
              <p className="mt-1 text-3xl font-bold tracking-tight">{value}</p>
            </div>
          ))}
        </div>
      )}

      {dashboard && <DashboardCharts dashboard={dashboard} />}

      {dashboard && dashboard.weak_topics.length > 0 && (
        <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 shadow-sm">
          <h2 className="text-lg font-semibold">Weak topics to revise</h2>
          <p className="mt-1 text-sm text-amber-800">
            These topics scored below 6 most often. Practice them next.
          </p>
          <ul className="mt-3 flex flex-wrap gap-2">
            {dashboard.weak_topics.map((item) => (
              <li
                key={item.topic}
                className="rounded-full bg-amber-100 px-3 py-1 text-sm font-medium text-amber-900"
              >
                {item.topic} × {item.count}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className="text-lg font-semibold">History</h2>
        {sessions.length === 0 ? (
          <div className="mt-3 rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
            <p className="font-medium">No interviews yet</p>
            <p className="mx-auto mt-1 max-w-sm text-sm text-slate-500">
              Your first mock interview takes about five minutes and gives you
              scored feedback plus weak topics to revise.
            </p>
            <Link
              href="/interview/new"
              className="mt-4 inline-block rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700"
            >
              Start your first interview
            </Link>
          </div>
        ) : (
          <ul className="mt-3 space-y-3">
            {sessions.map((session) => (
              <li key={session.id}>
                <Link
                  href={`/interview/${session.id}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-slate-400 hover:shadow"
                >
                  <div>
                    <p className="font-semibold">{session.role}</p>
                    <p className="text-sm text-slate-500">
                      {session.topics.join(", ") || "General"} · {session.difficulty} ·{" "}
                      {new Date(session.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="text-right">
                    {session.status === "completed" ? (
                      <p className="text-lg font-bold">
                        {session.overall_score?.toFixed(1)} / 10
                      </p>
                    ) : (
                      <p className="font-medium text-amber-600">
                        In progress · {session.answered_questions}/
                        {session.total_questions} answered
                      </p>
                    )}
                    {session.match_score !== null && (
                      <p className="text-sm text-slate-500">
                        Resume–JD match {session.match_score.toFixed(0)}%
                      </p>
                    )}
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
