"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  api,
  getToken,
  type CodingSessionSummary,
} from "@/lib/api";

const LANGUAGES = [
  { value: "java", label: "Java" },
  { value: "python", label: "Python" },
  { value: "javascript", label: "JavaScript" },
  { value: "cpp", label: "C++" },
];

export default function CodingPage() {
  const router = useRouter();
  const [role, setRole] = useState("Java Developer");
  const [skillsText, setSkillsText] = useState("Arrays, Hash Map");
  const [language, setLanguage] = useState("java");
  const [difficulty, setDifficulty] = useState("easy");
  const [history, setHistory] = useState<CodingSessionSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api.listCodingSessions().then(setHistory).catch(() => setHistory([]));
  }, [router]);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const session = await api.createCodingSession({
        role,
        skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
        language,
        difficulty,
      });
      router.push(`/coding/${session.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create coding session");
      setLoading(false);
    }
  }

  const inputClass =
    "w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200";

  return (
    <div className="space-y-6">
      <div className="mx-auto max-w-2xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold tracking-tight">Coding interview</h1>
        <p className="mt-1 text-sm text-slate-500">
          One stdin/stdout problem in a real code editor. Run with your own
          input, submit against the test cases, get feedback.
        </p>
        <form onSubmit={onSubmit} className="mt-6 space-y-5">
          <div>
            <label htmlFor="coding-role" className="mb-1 block text-sm font-medium">Role</label>
            <input id="coding-role" required value={role} onChange={(e) => setRole(e.target.value)} className={inputClass} />
          </div>
          <div>
            <label htmlFor="coding-skills" className="mb-1 block text-sm font-medium">Skills (comma separated)</label>
            <input id="coding-skills" value={skillsText} onChange={(e) => setSkillsText(e.target.value)} className={inputClass} placeholder="Arrays, Strings, Dynamic Programming" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="coding-language" className="mb-1 block text-sm font-medium">Language</label>
              <select id="coding-language" value={language} onChange={(e) => setLanguage(e.target.value)} className={inputClass}>
                {LANGUAGES.map((l) => (
                  <option key={l.value} value={l.value}>{l.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="coding-difficulty" className="mb-1 block text-sm font-medium">Difficulty</label>
              <select id="coding-difficulty" value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className={inputClass}>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>
          </div>
          {error && (
            <p className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
          )}
          <button type="submit" disabled={loading} className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50">
            {loading ? "Generating problem…" : "Start coding session"}
          </button>
        </form>
      </div>

      <div className="mx-auto max-w-2xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold">Coding history</h2>
        {history.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No coding sessions yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100">
            {history.map((session) => (
              <li key={session.id} className="py-3">
                <Link href={`/coding/${session.id}`} className="font-medium text-slate-900 hover:underline">
                  {session.title}
                </Link>
                <p className="text-sm text-slate-500">
                  {session.difficulty} · {session.language} · {session.status}
                  {session.best_total !== null &&
                    ` · best ${session.best_passed}/${session.best_total} tests`}
                  {` · ${session.attempt_count} attempt(s)`}
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
