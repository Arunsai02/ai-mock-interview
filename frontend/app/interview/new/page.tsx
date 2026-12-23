"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, getToken } from "@/lib/api";

const SUGGESTED_TOPICS = [
  "Java",
  "Spring Boot",
  "JavaScript",
  "React",
  "Python",
  "SQL",
  "REST API",
  "Data Structures",
  "HR",
];

export default function NewInterviewPage() {
  const router = useRouter();
  const [role, setRole] = useState("Java Developer");
  const [topicsText, setTopicsText] = useState("Java, Spring Boot, SQL");
  const [difficulty, setDifficulty] = useState("medium");
  const [jobDescription, setJobDescription] = useState("");
  const [numQuestions, setNumQuestions] = useState(5);
  const [language, setLanguage] = useState("English");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [hasResume, setHasResume] = useState<boolean | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api
      .me()
      .then((user) => setHasResume(user.has_resume))
      .catch(() => setHasResume(false));
  }, [router]);

  async function onResumeSelected(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadMessage(null);
    setError(null);
    try {
      const result = await api.uploadResume(file);
      setHasResume(true);
      setUploadMessage(
        `Resume saved (${result.character_count.toLocaleString()} characters extracted). Questions will reference your projects and skills.`,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Resume upload failed");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  function addTopic(topic: string) {
    const current = topicsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    if (!current.some((t) => t.toLowerCase() === topic.toLowerCase())) {
      setTopicsText([...current, topic].join(", "));
    }
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const session = await api.createSession({
        role,
        topics: topicsText
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        difficulty,
        job_description: jobDescription.trim() || undefined,
        num_questions: numQuestions,
        language,
      });
      router.push(`/interview/${session.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create interview");
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <h1 className="text-2xl font-bold tracking-tight">New mock interview</h1>
      <p className="mt-1 text-sm text-slate-500">
        Five minutes, scored feedback, weak topics at the end.
      </p>
      <form onSubmit={onSubmit} className="mt-6 space-y-5">
        <div>
          <label htmlFor="role" className="mb-1 block text-sm font-medium">
            Role
          </label>
          <input
            id="role"
            required
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            placeholder="e.g. Java Developer"
          />
        </div>

        <div>
          <label htmlFor="topics" className="mb-1 block text-sm font-medium">
            Topics (comma separated)
          </label>
          <input
            id="topics"
            value={topicsText}
            onChange={(e) => setTopicsText(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            placeholder="Java, Spring Boot, SQL"
          />
          <div className="mt-2 flex flex-wrap gap-2">
            {SUGGESTED_TOPICS.map((topic) => (
              <button
                key={topic}
                type="button"
                onClick={() => addTopic(topic)}
                className="rounded-full border border-slate-300 px-3 py-1 text-xs font-medium hover:bg-slate-100"
              >
                + {topic}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="difficulty" className="mb-1 block text-sm font-medium">
              Difficulty
            </label>
            <select
              id="difficulty"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
          <div>
            <label htmlFor="numQuestions" className="mb-1 block text-sm font-medium">
              Number of questions
            </label>
            <input
              id="numQuestions"
              type="number"
              min={1}
              max={15}
              value={numQuestions}
              onChange={(e) => setNumQuestions(Number(e.target.value))}
              className="w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            />
          </div>
        </div>

        <div>
          <label htmlFor="language" className="mb-1 block text-sm font-medium">
            Interview language
          </label>
          <select
            id="language"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
          >
            {["English", "Hindi", "Telugu", "Tamil", "Kannada", "Malayalam", "Marathi", "Bengali", "Spanish", "French", "German"].map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
          <p className="mt-1 text-xs text-slate-500">
            Real-LLM mode generates in this language; mock bank is English.
          </p>
        </div>

        <div>
          <label htmlFor="jd" className="mb-1 block text-sm font-medium">
            Job description (optional)
          </label>
          <textarea
            id="jd"
            rows={5}
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            placeholder="Paste the job description here — questions will be tailored to it when a real LLM is configured."
          />
        </div>

        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4">
          <p className="text-sm font-medium">Resume (optional, PDF)</p>
          <p className="mt-1 text-sm text-slate-500">
            {hasResume === null
              ? "Checking for a saved resume…"
              : hasResume
                ? "A resume is on file — questions can reference your projects and skills. Upload a new one to replace it."
                : "Upload your resume so questions can reference your actual projects and skills. Only the extracted text is stored, never the PDF."}
          </p>
          <label className="mt-3 inline-block cursor-pointer rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium shadow-sm transition hover:bg-slate-100">
            {uploading ? "Uploading…" : hasResume ? "Replace resume" : "Upload resume PDF"}
            <input
              type="file"
              accept="application/pdf"
              className="hidden"
              disabled={uploading}
              onChange={onResumeSelected}
            />
          </label>
          {uploadMessage && (
            <p className="mt-2 text-sm font-medium text-emerald-700">{uploadMessage}</p>
          )}
        </div>

        {error && (
          <p className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
        >
          {loading ? "Generating questions…" : "Start interview"}
        </button>
      </form>
    </div>
  );
}
