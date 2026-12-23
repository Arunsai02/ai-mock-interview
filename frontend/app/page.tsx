"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { api, saveAuth } from "@/lib/api";

const FEATURES: [string, string][] = [
  [
    "Role-based questions",
    "Questions tailored to your role, topics, difficulty and job description — upload your resume and they reference your projects too.",
  ],
  [
    "Rubric scoring",
    "Every answer scored on correctness, depth, clarity and examples, with strengths, gaps and an ideal-answer outline.",
  ],
  [
    "Weak-topic tracking",
    "Dashboard charts show your score trend and per-topic averages, so you know exactly what to revise next.",
  ],
];

export default function HomePage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function demoLogin() {
    setLoading(true);
    setError(null);
    try {
      const auth = await api.demoLogin();
      saveAuth(auth);
      router.push("/dashboard");
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message} — is the backend running on port 8000?`
          : "Demo login failed",
      );
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl py-10 text-center sm:py-16">
      <p className="text-sm font-semibold uppercase tracking-widest text-slate-500">
        AI Mock Interview
      </p>
      <h1 className="mt-3 text-4xl font-bold tracking-tight sm:text-5xl">
        Practice interviews with scored feedback
      </h1>
      <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600">
        Pick a role and topics, answer questions one at a time, get follow-ups
        when your answer is shallow, and see your weak topics on a dashboard.
      </p>

      <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
        <button
          onClick={demoLogin}
          disabled={loading}
          className="rounded-md bg-slate-900 px-6 py-3 font-medium text-white shadow-sm transition hover:bg-slate-700 disabled:opacity-50"
        >
          {loading ? "Signing in…" : "Try the demo"}
        </button>
        <Link
          href="/register"
          className="rounded-md border border-slate-300 bg-white px-6 py-3 font-medium shadow-sm transition hover:bg-slate-100"
        >
          Create account
        </Link>
      </div>
      <p className="mt-3 text-sm text-slate-500">
        Demo login: demo@mockinterview.test / Password123 — no sign-up needed.
      </p>
      {error && (
        <p className="mx-auto mt-4 max-w-md rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </p>
      )}

      <div className="mt-14 grid gap-4 text-left sm:grid-cols-3">
        {FEATURES.map(([title, text]) => (
          <div
            key={title}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow"
          >
            <h2 className="font-semibold">{title}</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
