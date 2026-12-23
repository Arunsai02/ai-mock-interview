"use client";

// Real-time conversational voice interview (ROADMAP Phase 10).
// Turn-based loop in the browser: the interviewer speaks the question
// (speechSynthesis), you answer by voice (MediaRecorder -> /transcribe),
// the answer is evaluated, and feedback is spoken back. It reuses the
// normal session/evaluation/speech-analysis APIs — no separate realtime
// provider is required; transcription needs the LLM API key (mock mode
// shows the clear message and typing still works).
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import SpeechAnalysisCard from "@/components/SpeechAnalysisCard";
import VoiceRecorder from "@/components/VoiceRecorder";
import {
  api,
  getToken,
  type Answer,
  type Question,
  type SpeechAnalysis,
} from "@/lib/api";

function speak(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1;
  window.speechSynthesis.speak(utterance);
}

export default function VoiceInterviewPage() {
  const router = useRouter();
  const [role, setRole] = useState("Java Developer");
  const [topicsText, setTopicsText] = useState("Java, Data Structures");
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [question, setQuestion] = useState<Question | null>(null);
  const [answerText, setAnswerText] = useState("");
  const [evaluation, setEvaluation] = useState<Answer | null>(null);
  const [speech, setSpeech] = useState<SpeechAnalysis | null>(null);
  const [finished, setFinished] = useState(false);
  const [overall, setOverall] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const spokenQuestionId = useRef<number | null>(null);

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  useEffect(() => {
    if (question && spokenQuestionId.current !== question.id) {
      spokenQuestionId.current = question.id;
      speak(question.question_text);
    }
  }, [question]);

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const session = await api.createSession({
        role,
        topics: topicsText.split(",").map((t) => t.trim()).filter(Boolean),
        difficulty: "medium",
        num_questions: 3,
      });
      setSessionId(session.id);
      setQuestion(session.current_question);
      setFinished(false);
      setEvaluation(null);
      setOverall(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start");
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    if (!sessionId || !question) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.submitAnswer(sessionId, question.id, answerText);
      setEvaluation(result.evaluation);
      setAnswerText("");
      speak(
        `You scored ${result.evaluation.average_score.toFixed(1)} out of 10. ` +
          (result.evaluation.gaps[0] ?? "Good answer."),
      );
      if (result.next_question) {
        setQuestion(result.next_question);
      } else {
        setFinished(true);
        setOverall(result.overall_score);
        speak(`Interview complete. Overall score ${result.overall_score} out of 10.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit");
    } finally {
      setBusy(false);
    }
  }

  const inputClass =
    "w-full rounded-md border border-slate-300 px-3 py-2 shadow-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold tracking-tight">Voice interview</h1>
        <p className="mt-1 text-sm text-slate-500">
          Conversational mode: the interviewer speaks each question, you
          answer by voice, feedback is spoken back. Allow microphone and
          sound. Transcription needs the backend API key; typing works too.
        </p>
        {!sessionId && (
          <div className="mt-5 space-y-4">
            <input aria-label="Role" value={role} onChange={(e) => setRole(e.target.value)} className={inputClass} />
            <input aria-label="Topics" value={topicsText} onChange={(e) => setTopicsText(e.target.value)} className={inputClass} />
            <button
              onClick={start}
              disabled={busy}
              className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
            >
              {busy ? "Starting…" : "Start voice interview (3 questions)"}
            </button>
          </div>
        )}
        {error && (
          <p className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>
        )}
      </div>

      {question && !finished && (
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {question.topic}
          </p>
          <h2 className="text-lg font-semibold">{question.question_text}</h2>
          <button
            onClick={() => speak(question.question_text)}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100"
          >
            🔊 Hear question again
          </button>
          <VoiceRecorder
            disabled={busy}
            onTranscript={(text, meta) => {
              setAnswerText(text);
              if (sessionId) {
                api
                  .analyzeSpeech({
                    transcript: text,
                    duration_seconds: meta?.durationSeconds,
                    pause_count: meta?.pauseCount,
                    longest_pause_seconds: meta?.longestPauseSeconds,
                    session_id: sessionId,
                    question_id: question.id,
                  })
                  .then(setSpeech)
                  .catch(() => undefined);
              }
            }}
          />
          <textarea
            aria-label="Your answer"
            rows={5}
            value={answerText}
            onChange={(e) => setAnswerText(e.target.value)}
            placeholder="Your spoken answer appears here — edit if needed, or type."
            className={inputClass}
          />
          <button
            onClick={submit}
            disabled={busy || !answerText.trim()}
            className="w-full rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            {busy ? "Evaluating…" : "Submit answer"}
          </button>
        </section>
      )}

      {evaluation && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold">
            Feedback: {evaluation.average_score.toFixed(1)}/10
          </h2>
          {evaluation.strengths.map((item) => (
            <p key={item} className="mt-1 text-sm text-emerald-700">+ {item}</p>
          ))}
          {evaluation.gaps.map((item) => (
            <p key={item} className="mt-1 text-sm text-amber-700">→ {item}</p>
          ))}
        </section>
      )}
      {speech && <SpeechAnalysisCard analysis={speech} />}
      {finished && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 text-center shadow-sm">
          <p className="text-sm text-slate-500">Voice interview complete</p>
          <p className="mt-1 text-4xl font-bold">{overall?.toFixed(1)} / 10</p>
          <button
            onClick={() => {
              setSessionId(null);
              setQuestion(null);
              setFinished(false);
              setEvaluation(null);
              setSpeech(null);
            }}
            className="mt-4 rounded-md bg-slate-900 px-4 py-2.5 font-medium text-white hover:bg-slate-700"
          >
            Start another
          </button>
        </section>
      )}
    </div>
  );
}
