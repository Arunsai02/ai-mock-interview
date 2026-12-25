"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { api, saveAuth } from "@/lib/api";

const FEATURES: [string, string, string][] = [
  ["01", "Role-based questions", "Tailored questions based on your role, skills, difficulty and job description."],
  ["02", "Actionable scoring", "Detailed feedback on correctness, depth, clarity and real-world examples."],
  ["03", "Progress tracking", "Spot repeated weak topics and measure improvement across every session."],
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
    <div className="relative isolate overflow-hidden">
      <div className="absolute inset-x-0 top-0 -z-10 h-[680px] bg-[radial-gradient(circle_at_75%_25%,rgba(199,210,254,0.55),transparent_28%),linear-gradient(135deg,#f8fafc_0%,#ffffff_58%,#eef2ff_100%)]" />
      <section className="mx-auto grid min-h-[520px] max-w-7xl items-center gap-10 px-5 py-12 lg:grid-cols-[1.08fr_0.92fr] lg:gap-14 lg:px-8 lg:py-12">
        <div>
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-100 bg-white/80 px-3 py-1.5 text-xs font-bold uppercase tracking-[0.16em] text-indigo-700 shadow-sm">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            Interview practice, refined
          </div>
          <h1 className="max-w-3xl text-5xl font-black leading-[1.02] tracking-[-0.045em] text-slate-950 sm:text-6xl lg:text-[72px]">
            Be ready for the
            <span className="block text-indigo-600">question that matters.</span>
          </h1>
          <p className="mt-7 max-w-xl text-lg leading-8 text-slate-600 sm:text-xl">
            Practice realistic interviews, receive precise feedback, and turn every weak answer into a stronger one.
          </p>

          <div className="mt-9 flex flex-wrap items-center gap-3">
            <button
              onClick={demoLogin}
              disabled={loading}
              className="inline-flex h-12 items-center gap-2 rounded-xl bg-indigo-600 px-6 font-bold text-white shadow-[0_12px_30px_rgba(79,70,229,0.25)] transition hover:-translate-y-0.5 hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Opening workspace…" : "Try the demo"}
              {!loading && <span aria-hidden="true">→</span>}
            </button>
            <Link href="/register" className="inline-flex h-12 items-center rounded-xl border border-slate-300 bg-white px-6 font-bold text-slate-800 shadow-sm transition hover:border-slate-400 hover:bg-slate-50">
              Create account
            </Link>
          </div>
          {error && (
            <p className="mt-4 max-w-xl rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
          )}
          <div className="mt-6 flex items-center gap-3 text-sm text-slate-500">
            <div className="flex -space-x-2">
              {["JD", "RK", "AM"].map((initials) => (
                <span key={initials} className="grid h-8 w-8 place-items-center rounded-full border-2 border-white bg-slate-900 text-[9px] font-bold text-white">{initials}</span>
              ))}
            </div>
            <span><strong className="text-slate-800">No sign-up needed</strong> for the demo</span>
          </div>
        </div>

        <div className="relative mx-auto w-full max-w-[520px]">
          <div className="absolute -inset-8 -z-10 rounded-[48px] bg-indigo-100/60 blur-2xl" />
          <div className="rounded-[28px] border border-slate-200/80 bg-white p-3 shadow-[0_30px_80px_rgba(30,41,59,0.16)]">
            <div className="rounded-[20px] bg-slate-950 p-5 text-white">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.18em] text-indigo-300">Live interview</p>
                  <p className="mt-1 text-lg font-bold">Senior React Developer</p>
                </div>
                <span className="rounded-full bg-white/10 px-3 py-1.5 text-xs font-bold">02:18</span>
              </div>
              <div className="mt-5 rounded-2xl bg-white/[0.07] p-5">
                <p className="text-xs font-semibold text-slate-400">QUESTION 3 OF 6</p>
                <p className="mt-3 text-base leading-7">How would you optimize a React application experiencing unnecessary re-renders?</p>
              </div>
              <div className="mt-4 rounded-2xl border border-white/10 p-4">
                <div className="flex items-center gap-2 text-xs font-semibold text-slate-400">
                  <span className="h-2 w-2 rounded-full bg-emerald-400" />
                  Your answer
                </div>
                <div className="mt-3 space-y-2">
                  <div className="h-2 w-full rounded-full bg-white/10" />
                  <div className="h-2 w-11/12 rounded-full bg-white/10" />
                  <div className="h-2 w-7/12 rounded-full bg-white/10" />
                </div>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3 p-3">
              {[["Depth", "8.6"], ["Clarity", "9.1"], ["Examples", "7.8"]].map(([label, score]) => (
                <div key={label} className="rounded-xl bg-slate-50 px-3 py-4 text-center">
                  <p className="text-xs font-semibold text-slate-500">{label}</p>
                  <p className="mt-1 text-xl font-black text-slate-950">{score}</p>
                </div>
              ))}
            </div>
          </div>
          <div className="absolute -bottom-6 -left-5 hidden rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xl sm:flex sm:items-center sm:gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-emerald-100 text-sm text-emerald-700">✓</span>
            <div>
              <p className="text-xs text-slate-500">Overall score</p>
              <p className="font-black text-slate-950">86 / 100</p>
            </div>
          </div>
        </div>
      </section>

      <section className="border-y border-slate-200 bg-white">
        <div className="mx-auto grid w-full max-w-7xl grid-cols-1 gap-4 px-5 py-6 sm:grid-cols-2 lg:grid-cols-3 lg:px-8">
          {FEATURES.map(([number, title, text]) => (
            <div key={title} className="min-w-0 rounded-2xl border border-slate-200 bg-white p-6">
              <span className="text-xs font-black tracking-[0.2em] text-indigo-600">{number}</span>
              <h2 className="mt-3 text-lg font-bold text-slate-950">{title}</h2>
              <p className="mt-2 break-words text-sm leading-6 text-slate-600">{text}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
