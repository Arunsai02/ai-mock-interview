"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, getToken, type AdminStats } from "@/lib/api";

export default function AdminPage() {
  const router = useRouter();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api
      .adminStats()
      .then(setStats)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load admin stats"),
      );
  }, [router]);

  if (error) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-bold">Admin dashboard</h1>
        <p className="mt-2 text-sm text-red-700">{error}</p>
        <p className="mt-1 text-sm text-slate-500">
          Set <code>ADMIN_EMAILS=your@email.com</code> in backend/.env and restart.
        </p>
      </div>
    );
  }
  if (!stats) return <p className="text-slate-500">Loading admin stats…</p>;

  const cards: [string, number][] = [
    ["Users", stats.users],
    ["Interview sessions", stats.interview_sessions],
    ["Coding sessions", stats.coding_sessions],
    ["Coding attempts", stats.coding_attempts],
    ["Bank questions", stats.bank_questions],
    ["Speech analyses", stats.speech_analyses],
    ["ATS analyses", stats.ats_analyses],
    ["Bookmarks", stats.bookmarks],
    ["Reminders", stats.reminders],
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold tracking-tight">Admin dashboard</h1>
      <div className="grid gap-4 sm:grid-cols-3">
        {cards.map(([label, value]) => (
          <div key={label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-sm text-slate-500">{label}</p>
            <p className="mt-1 text-3xl font-bold">{value}</p>
          </div>
        ))}
      </div>
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="font-semibold">Recent users</h2>
        <ul className="mt-2 space-y-1 text-sm">
          {stats.recent_users.map((user) => (
            <li key={user.id}>
              {user.name} — {user.email}
              {user.is_admin && <span className="ml-2 rounded-full bg-slate-900 px-2 py-0.5 text-xs text-white">admin</span>}
            </li>
          ))}
        </ul>
        <p className="mt-3 text-sm text-slate-500">
          Usage counts above proxy API usage (sessions/attempts/analyses).
          Manage bank questions via the question-bank API
          (DELETE /extras/admin/bank-questions/{"{id}"}).
        </p>
      </section>
    </div>
  );
}
