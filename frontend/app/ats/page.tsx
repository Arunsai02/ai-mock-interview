"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, getToken, type AtsAnalysis } from "@/lib/api";

interface JdDraft {
  title: string;
  text: string;
}

const inputClass =
  "w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200";

function Chips({ items, tone }: { items: string[]; tone: "green" | "amber" | "slate" }) {
  if (items.length === 0) return <span className="text-sm text-slate-500">none</span>;
  const classes =
    tone === "green"
      ? "bg-emerald-100 text-emerald-900"
      : tone === "amber"
        ? "bg-amber-100 text-amber-900"
        : "bg-slate-100 text-slate-700";
  return (
    <span className="flex flex-wrap gap-1.5">
      {items.map((item) => (
        <span key={item} className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${classes}`}>
          {item}
        </span>
      ))}
    </span>
  );
}

export default function AtsPage() {
  const router = useRouter();
  const [resumeText, setResumeText] = useState("");
  const [useSaved, setUseSaved] = useState(false);
  const [hasResume, setHasResume] = useState(false);
  const [jds, setJds] = useState<JdDraft[]>([{ title: "", text: "" }]);
  const [result, setResult] = useState<AtsAnalysis | null>(null);
  const [history, setHistory] = useState<AtsAnalysis[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api.me().then((user) => setHasResume(user.has_resume)).catch(() => {});
    api.listAtsAnalyses().then(setHistory).catch(() => {});
  }, [router]);

  const validJds = jds
    .filter((jd) => jd.text.trim())
    .map((jd) => ({ title: jd.title.trim() || "Job description", text: jd.text }));

  async function analyze() {
    setLoading(true);
    setError(null);
    try {
      const analysis = await api.analyzeResume({
        resume_text: useSaved ? undefined : resumeText,
        use_saved_resume: useSaved,
        job_descriptions: validJds,
      });
      setResult(analysis);
      setHistory((prev) => [analysis, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setLoading(false);
    }
  }

  async function onUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const analysis = await api.analyzeResumeUpload(file, validJds);
      setResult(analysis);
      setHasResume(true);
      setHistory((prev) => [analysis, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload analysis failed");
    } finally {
      setLoading(false);
      event.target.value = "";
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold tracking-tight">ATS resume analyzer</h1>
        <p className="mt-1 text-sm text-slate-500">
          Check sections, skills, weak bullets and keyword match against one
          or more job descriptions. Downloadable PDF report included.
        </p>

        <div className="mt-6 space-y-5">
          <div>
            <label className="flex items-center gap-2 text-sm font-medium">
              <input
                type="checkbox"
                checked={useSaved}
                disabled={!hasResume}
                onChange={(e) => setUseSaved(e.target.checked)}
                className="h-4 w-4"
              />
              Use my saved resume {hasResume ? "" : "(none on file yet)"}
            </label>
            {!useSaved && (
              <textarea
                aria-label="Resume text"
                rows={8}
                value={resumeText}
                onChange={(e) => setResumeText(e.target.value)}
                placeholder="Paste your resume text here…"
                className={`${inputClass} mt-2`}
              />
            )}
            <label className="mt-3 inline-block cursor-pointer rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium shadow-sm transition hover:bg-slate-100">
              Or upload resume PDF
              <input type="file" accept="application/pdf" className="hidden" onChange={onUpload} />
            </label>
          </div>

          {jds.map((jd, index) => (
            <div key={index} className="rounded-lg border border-slate-200 p-4">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor={`jd-title-${index}`} className="text-sm font-medium">
                  Job description {index + 1}
                </label>
                {jds.length > 1 && (
                  <button
                    onClick={() => setJds(jds.filter((_, i) => i !== index))}
                    className="text-sm text-slate-500 hover:text-slate-900"
                  >
                    Remove
                  </button>
                )}
              </div>
              <input
                id={`jd-title-${index}`}
                value={jd.title}
                onChange={(e) =>
                  setJds(jds.map((item, i) => (i === index ? { ...item, title: e.target.value } : item)))
                }
                placeholder="Title, e.g. Java Developer at X"
                className={`${inputClass} mt-2`}
              />
              <textarea
                aria-label={`Job description ${index + 1} text`}
                rows={5}
                value={jd.text}
                onChange={(e) =>
                  setJds(jds.map((item, i) => (i === index ? { ...item, text: e.target.value } : item)))
                }
                placeholder="Paste the job description…"
                className={`${inputClass} mt-2`}
              />
            </div>
          ))}
          {jds.length < 5 && (
            <button
              onClick={() => setJds([...jds, { title: "", text: "" }])}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100"
            >
              + Compare another JD
            </button>
          )}

          {error && (
            <p className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
          )}
          <button
            onClick={analyze}
            disabled={loading}
            className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            {loading ? "Analyzing…" : "Analyze resume"}
          </button>
        </div>
      </div>

      {result && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-xl font-bold">
              ATS score: {result.ats_score}/100{" "}
              <span className="text-sm font-normal text-slate-500">({result.source})</span>
            </h2>
            <button
              onClick={() => api.downloadAtsReport(result.id).catch((err) => setError(String(err)))}
              className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"
            >
              Download PDF report
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <h3 className="font-semibold">Skills found</h3>
              <div className="mt-1"><Chips items={result.extracted.skills} tone="slate" /></div>
            </div>
            <div>
              <h3 className="font-semibold">Missing sections</h3>
              <div className="mt-1"><Chips items={result.extracted.missing_sections} tone="amber" /></div>
            </div>
          </div>

          {result.jd_results.map((jd) => (
            <div key={jd.title} className="rounded-lg border border-slate-200 p-4">
              <h3 className="font-semibold">{jd.title}: {jd.score}/100 match</h3>
              <p className="mt-2 text-sm font-medium">Matched skills</p>
              <Chips items={jd.matched_skills} tone="green" />
              <p className="mt-2 text-sm font-medium">Missing skills</p>
              <Chips items={jd.missing_skills} tone="amber" />
              <p className="mt-2 text-sm font-medium">
                Missing keywords (coverage {jd.keyword_coverage}%)
              </p>
              <Chips items={jd.missing_keywords} tone="amber" />
            </div>
          ))}

          {result.extracted.weak_bullets.length > 0 && (
            <div>
              <h3 className="font-semibold">Weak-verb bullets</h3>
              <ul className="mt-1 space-y-1 text-sm text-slate-700">
                {result.extracted.weak_bullets.map((item) => (
                  <li key={item.bullet}>
                    “{item.bullet}” — try <strong>{item.suggestion}</strong>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.improved_bullets.length > 0 && (
            <div>
              <h3 className="font-semibold">Improved bullets</h3>
              <ul className="mt-1 space-y-2 text-sm">
                {result.improved_bullets.map((item) => (
                  <li key={item.original} className="rounded-lg bg-slate-50 p-3">
                    <span className="block text-slate-500 line-through">{item.original}</span>
                    <span className="block font-medium">{item.improved}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.suggestions.length > 0 && (
            <div>
              <h3 className="font-semibold">Suggestions</h3>
              <ul className="mt-1 list-inside list-disc text-sm text-slate-700">
                {result.suggestions.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {history.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold">Past analyses</h2>
          <ul className="mt-2 divide-y divide-slate-100 text-sm">
            {history.map((item) => (
              <li key={item.id} className="flex justify-between py-2">
                <button onClick={() => setResult(item)} className="font-medium hover:underline">
                  Analysis #{item.id} ({item.resume_source})
                </button>
                <span>{item.ats_score}/100</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
