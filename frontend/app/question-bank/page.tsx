"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  api,
  getToken,
  type BankQuestion,
  type GroundedGenerateResponse,
} from "@/lib/api";

const CATEGORIES = ["", "Technical", "HR", "Behavioral", "Coding"];
const inputClass =
  "w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200";

function QuestionCard({ question }: { question: BankQuestion }) {
  const [showAnswer, setShowAnswer] = useState(false);
  const [bookmarked, setBookmarked] = useState(false);
  return (
    <li className="rounded-lg border border-slate-200 p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {question.category} · {question.topic} · {question.difficulty}
        {question.similarity !== null &&
          ` · similarity ${(question.similarity * 100).toFixed(0)}%`}
      </p>
      <p className="mt-1 font-medium">{question.question_text}</p>
      {question.skill_tags.length > 0 && (
        <p className="mt-1 text-sm text-slate-500">
          Skills: {question.skill_tags.join(", ")}
        </p>
      )}
      <button
        onClick={async () => {
          try {
            await api.addBookmark({
              bank_question_id: question.id,
              question_text: question.question_text,
              topic: question.topic,
              category: question.category,
            });
            setBookmarked(true);
          } catch { /* already bookmarked or offline */ }
        }}
        className="mt-2 mr-3 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        {bookmarked ? "Bookmarked ✓" : "Bookmark"}
      </button>
      <button
        onClick={() => setShowAnswer(!showAnswer)}
        className="mt-2 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        {showAnswer ? "Hide answer outline" : "Show answer outline"}
      </button>
      {showAnswer && (
        <p className="mt-2 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
          {question.answer_outline || question.explanation || "No outline saved."}
        </p>
      )}
    </li>
  );
}

export default function QuestionBankPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [results, setResults] = useState<BankQuestion[]>([]);
  const [role, setRole] = useState("Java Developer");
  const [skillsText, setSkillsText] = useState("Java, Spring Boot");
  const [generated, setGenerated] = useState<GroundedGenerateResponse | null>(null);
  const [newQuestion, setNewQuestion] = useState("");
  const [newTopic, setNewTopic] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api.listQuestionBank().then(setResults).catch(() => {});
  }, [router]);

  async function search(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      setResults(
        query.trim()
          ? await api.searchQuestionBank(query, category || undefined)
          : await api.listQuestionBank(category || undefined),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      setGenerated(
        await api.generateGroundedQuestions({
          role,
          skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
          category: category || undefined,
          difficulty: "medium",
          count: 5,
        }),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setLoading(false);
    }
  }

  async function addQuestion() {
    setError(null);
    try {
      const created = await api.addBankQuestion({
        category: category || "Technical",
        topic: newTopic || "General",
        question_text: newQuestion,
        answer_outline: "",
        difficulty: "medium",
      });
      setResults((prev) => [created, ...prev]);
      setNewQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add question");
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold tracking-tight">Question bank</h1>
        <p className="mt-1 text-sm text-slate-500">
          Semantic search over Technical, HR, Behavioral and Coding
          questions (embeddings + pgvector in production). Generate a
          grounded practice set for your role and skills.
        </p>
        <form onSubmit={search} className="mt-5 flex flex-col gap-3 sm:flex-row">
          <input
            aria-label="Search questions"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. Java HashMap, React hooks, teamwork conflict…"
            className={inputClass}
          />
          <select
            aria-label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none focus:border-slate-900"
          >
            {CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item || "All categories"}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={loading}
            className="rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            Search
          </button>
        </form>

        <div className="mt-6 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-3">
          <input aria-label="Role" value={role} onChange={(e) => setRole(e.target.value)} className={inputClass} />
          <input aria-label="Skills" value={skillsText} onChange={(e) => setSkillsText(e.target.value)} className={inputClass} />
          <button
            onClick={generate}
            disabled={loading}
            className="rounded-md border border-slate-900 px-4 py-2.5 font-medium hover:bg-slate-100 disabled:opacity-50"
          >
            Generate grounded set
          </button>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <input aria-label="New question topic" value={newTopic} onChange={(e) => setNewTopic(e.target.value)} placeholder="Topic" className={inputClass} />
          <input aria-label="New question" value={newQuestion} onChange={(e) => setNewQuestion(e.target.value)} placeholder="Add your own question…" className={inputClass} />
          <button
            onClick={addQuestion}
            disabled={newQuestion.trim().length < 5}
            className="rounded-md border border-slate-300 px-4 py-2.5 font-medium hover:bg-slate-100 disabled:opacity-50"
          >
            Add question
          </button>
        </div>

        {error && (
          <p className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
        )}
      </div>

      {generated && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold">
            Grounded practice set{" "}
            <span className="text-sm font-normal text-slate-500">({generated.source})</span>
          </h2>
          <ol className="mt-3 list-inside list-decimal space-y-2 text-sm">
            {generated.questions.map((question, index) => (
              <li key={index}>
                <span className="font-medium">{question.question_text}</span>{" "}
                <span className="text-slate-500">({question.topic})</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="font-semibold">{results.length} question(s)</h2>
        <ul className="mt-3 space-y-3">
          {results.map((question) => (
            <QuestionCard key={question.id} question={question} />
          ))}
        </ul>
      </div>
    </div>
  );
}
