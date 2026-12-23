"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import MatchCard from "@/components/MatchCard";
import ScoreBar from "@/components/ScoreBar";
import SpeechAnalysisCard from "@/components/SpeechAnalysisCard";
import VoiceRecorder from "@/components/VoiceRecorder";
import {
  api,
  getToken,
  type Answer,
  type Question,
  type SessionDetail,
  type SpeechAnalysis,
} from "@/lib/api";

function FeedbackCard({ evaluation }: { evaluation: Answer }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">Feedback</h3>
        <span className="text-lg font-bold">
          {evaluation.average_score.toFixed(1)} / 10
        </span>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <ScoreBar label="Correctness" score={evaluation.correctness} />
        <ScoreBar label="Depth" score={evaluation.depth} />
        <ScoreBar label="Clarity" score={evaluation.clarity} />
        <ScoreBar label="Examples" score={evaluation.examples} />
      </div>
      {evaluation.strengths.length > 0 && (
        <div className="mt-4">
          <p className="text-sm font-semibold text-emerald-700">Strengths</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
            {evaluation.strengths.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {evaluation.gaps.length > 0 && (
        <div className="mt-3">
          <p className="text-sm font-semibold text-amber-700">Improve</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
            {evaluation.gaps.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {evaluation.ideal_answer_outline && (
        <div className="mt-3 rounded-md bg-slate-50 p-3">
          <p className="text-sm font-semibold">Ideal answer outline</p>
          <p className="mt-1 text-sm text-slate-700">
            {evaluation.ideal_answer_outline}
          </p>
        </div>
      )}
    </div>
  );
}

export default function InterviewPage() {
  const params = useParams();
  const router = useRouter();
  const sessionId = Number(params.id);

  const [session, setSession] = useState<SessionDetail | null>(null);
  const [currentQuestion, setCurrentQuestion] = useState<Question | null>(null);
  const [answerText, setAnswerText] = useState("");
  const [lastEvaluation, setLastEvaluation] = useState<Answer | null>(null);
  const [pendingNext, setPendingNext] = useState<Question | null>(null);
  const [finished, setFinished] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [speechAnalysis, setSpeechAnalysis] = useState<SpeechAnalysis | null>(null);

  const load = useCallback(async () => {
    const detail = await api.getSession(sessionId);
    setSession(detail);
    setCurrentQuestion(detail.current_question);
    setFinished(detail.status === "completed");
  }, [sessionId]);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    load()
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load interview"),
      )
      .finally(() => setLoading(false));
  }, [load, router]);

  async function submitAnswer(event: React.FormEvent) {
    event.preventDefault();
    if (!currentQuestion) return;
    setSubmitting(true);
    setError(null);
    try {
      const result = await api.submitAnswer(
        sessionId,
        currentQuestion.id,
        answerText,
      );
      setLastEvaluation(result.evaluation);
      setPendingNext(result.next_question);
      setFinished(result.session_status === "completed");
      setAnswerText("");
      // Refresh session totals/report data in the background.
      load().catch(() => undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit answer");
    } finally {
      setSubmitting(false);
    }
  }

  function continueInterview() {
    setLastEvaluation(null);
    setSpeechAnalysis(null);
    setCurrentQuestion(pendingNext);
    setPendingNext(null);
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl animate-pulse space-y-4" aria-label="Loading interview">
        <div className="h-8 w-64 rounded-md bg-slate-200" />
        <div className="h-2 w-full rounded-full bg-slate-200" />
        <div className="h-72 rounded-xl bg-slate-200" />
      </div>
    );
  }
  if (error && !session) return <p className="text-red-600">{error}</p>;
  if (!session) return null;

  const answeredCount = session.questions.filter((q) => q.answer).length;

  return (
    <div className="mx-auto max-w-3xl">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">{session.role} interview</h1>
          <p className="text-sm text-slate-500">
            {session.topics.join(", ") || "General"} · {session.difficulty} ·{" "}
            {answeredCount}/{session.total_questions} answered
          </p>
        </div>
        <Link href="/dashboard" className="text-sm font-medium underline">
          Back to dashboard
        </Link>
      </div>

      <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-200">
        <div
          className="h-full bg-slate-900 transition-all"
          style={{
            width: `${session.total_questions ? (answeredCount / session.total_questions) * 100 : 0}%`,
          }}
        />
      </div>

      {error && <p className="mt-4 text-sm text-red-600">{error}</p>}

      {/* Resume-JD match (step 6); hidden when no resume/JD was given */}
      <div className="mt-6">
        <MatchCard
          matchScore={session.match_score}
          matchedSkills={session.matched_skills}
          missingSkills={session.missing_skills}
        />
      </div>

      {/* Per-answer feedback, shown before moving on */}
      {lastEvaluation && (
        <div className="mt-6 space-y-4">
          <FeedbackCard evaluation={lastEvaluation} />
          {speechAnalysis && <SpeechAnalysisCard analysis={speechAnalysis} />}
          {pendingNext ? (
            <button
              onClick={continueInterview}
              className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700"
            >
              Next question
            </button>
          ) : (
            <button
              onClick={() => setLastEvaluation(null)}
              className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700"
            >
              View final report
            </button>
          )}
        </div>
      )}

      {/* Question flow */}
      {!lastEvaluation && !finished && currentQuestion && (
        <form
          onSubmit={submitAnswer}
          className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Question {currentQuestion.order_index + 1} of {session.total_questions} ·{" "}
            {currentQuestion.topic}
            {currentQuestion.is_follow_up && (
              <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-amber-900">
                Follow-up — go deeper
              </span>
            )}
          </p>
          <h2 className="mt-2 text-lg font-semibold">
            {currentQuestion.question_text}
          </h2>
          <div className="mt-4">
            <VoiceRecorder
              disabled={submitting}
              onTranscript={(text, meta) => {
                setAnswerText((prev) =>
                  prev.trim() ? `${prev.trim()}\n${text}` : text,
                );
                // Speech analysis (Phase 4) runs on the transcript +
                // recording metadata; audio is never stored.
                api
                  .analyzeSpeech({
                    transcript: text,
                    duration_seconds: meta?.durationSeconds,
                    pause_count: meta?.pauseCount,
                    longest_pause_seconds: meta?.longestPauseSeconds,
                    session_id: sessionId,
                    question_id: currentQuestion.id,
                  })
                  .then(setSpeechAnalysis)
                  .catch(() => undefined);
              }}
            />
            {speechAnalysis && (
              <div className="mt-3">
                <SpeechAnalysisCard analysis={speechAnalysis} />
              </div>
            )}
          </div>
          <textarea
            required
            rows={8}
            value={answerText}
            onChange={(e) => setAnswerText(e.target.value)}
            className="mt-3 w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            placeholder="Type your answer. Aim for 80-150 words: definition, how it works, a concrete example, and any trade-off."
          />
          <p className="mt-1 text-right text-xs text-slate-400">
            {answerText.trim() ? answerText.trim().split(/\s+/).length : 0} words
          </p>
          <button
            type="submit"
            disabled={submitting || !answerText.trim()}
            className="mt-3 w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            {submitting ? "Evaluating…" : "Submit answer"}
          </button>
        </form>
      )}

      {/* Final report */}
      {!lastEvaluation && finished && (
        <div className="mt-6 space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
            <p className="text-sm text-slate-500">Overall score</p>
            <p className="mt-1 text-5xl font-bold">
              {session.overall_score !== null
                ? `${session.overall_score.toFixed(1)} / 10`
                : "—"}
            </p>
            {session.weak_topics.length > 0 && (
              <div className="mt-4">
                <p className="text-sm font-semibold text-amber-700">
                  Weak topics to revise
                </p>
                <div className="mt-2 flex flex-wrap justify-center gap-2">
                  {session.weak_topics.map((topic) => (
                    <span
                      key={topic}
                      className="rounded-full bg-amber-100 px-3 py-1 text-sm font-medium text-amber-900"
                    >
                      {topic}
                    </span>
                  ))}
                </div>
              </div>
            )}
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <Link
                href="/interview/new"
                className="rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700"
              >
                Practice again
              </Link>
              <Link
                href="/dashboard"
                className="rounded-md border border-slate-300 px-4 py-2.5 font-medium hover:bg-slate-100"
              >
                Dashboard
              </Link>
            </div>
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-semibold">Question breakdown</h2>
            {session.questions.map((question) => (
              <div
                key={question.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Question {question.order_index + 1} · {question.topic}
                  {question.is_follow_up ? " · Follow-up" : ""}
                </p>
                <h3 className="mt-1 font-semibold">{question.question_text}</h3>
                {question.answer ? (
                  <>
                    <p className="mt-3 whitespace-pre-wrap rounded-md bg-slate-50 p-3 text-sm text-slate-700">
                      {question.answer.answer_text}
                    </p>
                    <div className="mt-4">
                      <FeedbackCard evaluation={question.answer} />
                    </div>
                  </>
                ) : (
                  <p className="mt-2 text-sm text-slate-500">Not answered.</p>
                )}
              </div>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}
