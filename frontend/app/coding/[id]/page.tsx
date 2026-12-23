"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import CodeEditor from "@/components/CodeEditor";
import {
  api,
  getToken,
  type CodingAttempt,
  type CodingSessionDetail,
} from "@/lib/api";

const LANGUAGES = [
  { value: "java", label: "Java" },
  { value: "python", label: "Python" },
  { value: "javascript", label: "JavaScript" },
  { value: "cpp", label: "C++" },
];

function ResultsPanel({ attempt }: { attempt: CodingAttempt }) {
  return (
    <div className="space-y-3">
      <h3 className="font-semibold">
        {attempt.kind === "submit"
          ? `Submission: ${attempt.passed_count}/${attempt.total_count} test cases passed`
          : "Run output"}
      </h3>
      {attempt.results.map((result, index) => (
        <div
          key={index}
          className={`rounded-lg border p-3 text-sm ${
            result.passed === true
              ? "border-emerald-200 bg-emerald-50"
              : result.passed === false
                ? "border-red-200 bg-red-50"
                : "border-slate-200 bg-slate-50"
          }`}
        >
          <p className="font-medium">
            {attempt.kind === "submit"
              ? `Test ${index + 1}: ${result.passed ? "Passed" : "Failed"}`
              : "Custom input run"}{" "}
            <span className="font-normal text-slate-500">
              ({result.status}
              {result.time_seconds !== null && ` · ${result.time_seconds}s`}
              {result.memory_kb !== null && ` · ${result.memory_kb} KB`})
            </span>
          </p>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            <div>
              <p className="text-xs font-medium uppercase text-slate-500">Input</p>
              <pre className="whitespace-pre-wrap rounded bg-white p-2">{result.stdin || "(empty)"}</pre>
            </div>
            <div>
              <p className="text-xs font-medium uppercase text-slate-500">Your output</p>
              <pre className="whitespace-pre-wrap rounded bg-white p-2">{result.stdout || "(empty)"}</pre>
            </div>
            {result.expected_stdout !== null && (
              <div>
                <p className="text-xs font-medium uppercase text-slate-500">Expected</p>
                <pre className="whitespace-pre-wrap rounded bg-white p-2">{result.expected_stdout}</pre>
              </div>
            )}
          </div>
          {result.compile_output && (
            <pre className="mt-2 whitespace-pre-wrap rounded bg-white p-2 text-red-700">{result.compile_output}</pre>
          )}
          {result.stderr && (
            <pre className="mt-2 whitespace-pre-wrap rounded bg-white p-2 text-red-700">{result.stderr}</pre>
          )}
        </div>
      ))}
      {attempt.feedback && (
        <div className="rounded-lg border border-slate-200 bg-white p-4 text-sm">
          <h4 className="font-semibold">
            Feedback{" "}
            <span className="font-normal text-slate-500">
              ({attempt.feedback.source === "llm" ? "AI" : "heuristic, mock mode"})
            </span>
          </h4>
          <p className="mt-1">
            Correctness {attempt.feedback.correctness}/10 · Quality{" "}
            {attempt.feedback.quality}/10 · Complexity{" "}
            {attempt.feedback.complexity}/10
          </p>
          {attempt.feedback.strengths.map((item) => (
            <p key={item} className="mt-1 text-emerald-700">+ {item}</p>
          ))}
          {attempt.feedback.gaps.map((item) => (
            <p key={item} className="mt-1 text-amber-700">→ {item}</p>
          ))}
          <p className="mt-2 text-slate-600">{attempt.feedback.complexity_note}</p>
        </div>
      )}
    </div>
  );
}

export default function CodingSessionPage() {
  const params = useParams();
  const router = useRouter();
  const sessionId = Number(params.id);
  const [session, setSession] = useState<CodingSessionDetail | null>(null);
  const [language, setLanguage] = useState("java");
  const [codeByLanguage, setCodeByLanguage] = useState<Record<string, string>>({});
  const [customInput, setCustomInput] = useState("");
  const [hints, setHints] = useState<string[]>([]);
  const [latestAttempt, setLatestAttempt] = useState<CodingAttempt | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api
      .getCodingSession(sessionId)
      .then((detail) => {
        setSession(detail);
        setLanguage(detail.language);
        setCodeByLanguage({ ...detail.question.starter_code });
        setHints(detail.revealed_hints);
        setCustomInput(detail.question.test_cases[0]?.stdin ?? "");
        const last = detail.attempts[detail.attempts.length - 1];
        if (last) setLatestAttempt(last);
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load session"),
      );
  }, [router, sessionId]);

  if (!session) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        {error ? (
          <p className="text-red-700">{error}</p>
        ) : (
          <p className="text-slate-500">Loading coding session…</p>
        )}
      </div>
    );
  }

  const question = session.question;
  const code = codeByLanguage[language] ?? "";

  async function revealHint() {
    setBusy("hint");
    setError(null);
    try {
      const result = await api.revealCodingHint(sessionId);
      if (result.hint) setHints((prev) => [...prev, result.hint as string]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load hint");
    } finally {
      setBusy(null);
    }
  }

  async function run() {
    setBusy("run");
    setError(null);
    try {
      setLatestAttempt(await api.runCode(sessionId, code, language, customInput));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Run failed");
    } finally {
      setBusy(null);
    }
  }

  async function submit() {
    setBusy("submit");
    setError(null);
    try {
      const attempt = await api.submitCode(sessionId, code, language);
      setLatestAttempt(attempt);
      setSession(await api.getCodingSession(sessionId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submit failed");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{question.title}</h1>
          <p className="text-sm text-slate-500">
            {question.topic} · {session.difficulty} · {session.role} ·{" "}
            {session.status}
            {question.source === "mock" && " · mock question bank"}
          </p>
        </div>
        <Link href="/coding" className="text-sm font-medium text-slate-600 hover:text-slate-900">
          ← All coding sessions
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <h2 className="font-semibold">Problem</h2>
            <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
              {question.description}
            </p>
          </div>
          {question.examples.map((example, index) => (
            <div key={index} className="rounded-lg bg-slate-50 p-3 text-sm">
              <p className="font-medium">Example {index + 1}</p>
              <p className="mt-1 text-xs font-medium uppercase text-slate-500">Input</p>
              <pre className="whitespace-pre-wrap">{example.input}</pre>
              <p className="mt-1 text-xs font-medium uppercase text-slate-500">Output</p>
              <pre className="whitespace-pre-wrap">{example.output}</pre>
              {example.explanation && <p className="mt-1 text-slate-600">{example.explanation}</p>}
            </div>
          ))}
          {question.constraints.length > 0 && (
            <div>
              <h3 className="font-semibold">Constraints</h3>
              <ul className="mt-1 list-inside list-disc text-sm text-slate-700">
                {question.constraints.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}
          <p className="text-sm text-slate-600">
            Expected complexity: time {question.expected_time_complexity || "—"},
            space {question.expected_space_complexity || "—"}
          </p>
          <div>
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">
                Hints ({hints.length}/{question.total_hints})
              </h3>
              <button
                onClick={revealHint}
                disabled={busy !== null || hints.length >= question.total_hints}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100 disabled:opacity-50"
              >
                {hints.length >= question.total_hints ? "No more hints" : "Reveal hint"}
              </button>
            </div>
            {hints.map((hint, index) => (
              <p key={index} className="mt-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
                Hint {index + 1}: {hint}
              </p>
            ))}
          </div>
        </section>

        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center gap-3">
            <label htmlFor="editor-language" className="text-sm font-medium">Language</label>
            <select
              id="editor-language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm shadow-sm outline-none focus:border-slate-900"
            >
              {LANGUAGES.map((l) => (
                <option key={l.value} value={l.value}>{l.label}</option>
              ))}
            </select>
            <button
              onClick={() =>
                setCodeByLanguage((prev) => ({
                  ...prev,
                  [language]: question.starter_code[language] ?? "",
                }))
              }
              className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-100"
            >
              Reset starter code
            </button>
          </div>

          <CodeEditor
            language={language}
            value={code}
            onChange={(value) =>
              setCodeByLanguage((prev) => ({ ...prev, [language]: value }))
            }
          />

          <div>
            <label htmlFor="custom-input" className="mb-1 block text-sm font-medium">
              Custom input (stdin)
            </label>
            <textarea
              id="custom-input"
              rows={4}
              value={customInput}
              onChange={(e) => setCustomInput(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm shadow-sm outline-none focus:border-slate-900"
            />
          </div>

          {error && (
            <p className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
          )}

          <div className="flex gap-3">
            <button
              onClick={run}
              disabled={busy !== null}
              className="rounded-md border border-slate-900 px-4 py-2.5 font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-50"
            >
              {busy === "run" ? "Running…" : "Run"}
            </button>
            <button
              onClick={submit}
              disabled={busy !== null}
              className="rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
            >
              {busy === "submit" ? "Submitting…" : "Submit"}
            </button>
          </div>

          {latestAttempt && <ResultsPanel attempt={latestAttempt} />}
        </section>
      </div>

      {session.attempts.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold">Attempt history</h2>
          <ul className="mt-2 divide-y divide-slate-100 text-sm">
            {[...session.attempts].reverse().map((attempt) => (
              <li key={attempt.id} className="flex flex-wrap justify-between gap-2 py-2">
                <span>
                  #{attempt.id} {attempt.kind} · {attempt.language}
                  {attempt.kind === "submit" &&
                    ` · ${attempt.passed_count}/${attempt.total_count} passed`}
                  {attempt.hints_used > 0 && ` · ${attempt.hints_used} hint(s) used`}
                </span>
                <button
                  onClick={() => setLatestAttempt(attempt)}
                  className="font-medium text-slate-600 hover:text-slate-900"
                >
                  View
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
