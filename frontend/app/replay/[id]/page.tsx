"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, getToken, type SessionReplay } from "@/lib/api";

export default function ReplayPage() {
  const params = useParams();
  const router = useRouter();
  const [replay, setReplay] = useState<SessionReplay | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    api
      .sessionReplay(Number(params.id))
      .then(setReplay)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load replay"));
  }, [params.id, router]);

  if (!replay) {
    return <p className={error ? "text-red-600" : "text-slate-500"}>{error ?? "Loading replay…"}</p>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Session replay</h1>
        <p className="text-sm text-slate-500">
          {replay.role} · {replay.topics.join(", ")} · {replay.difficulty} ·{" "}
          {replay.language}
          {replay.overall_score !== null && ` · overall ${replay.overall_score}/10`}
        </p>
        <Link href="/extras" className="text-sm font-medium underline">← Back to extras</Link>
      </div>
      {replay.transcript.map((item) => (
        <section key={item.order_index} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {item.topic}{item.is_follow_up ? " · follow-up" : ""}
            {item.average_score !== null && ` · ${item.average_score}/10`}
          </p>
          <p className="mt-1 font-semibold">Q: {item.question_text}</p>
          <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
            A: {item.answer_text ?? "(not answered)"}
          </p>
          {item.strengths.map((text) => (
            <p key={text} className="mt-1 text-sm text-emerald-700">+ {text}</p>
          ))}
          {item.gaps.map((text) => (
            <p key={text} className="mt-1 text-sm text-amber-700">→ {text}</p>
          ))}
          {item.speech && (
            <p className="mt-2 text-sm text-slate-500">
              Speech: clarity {String(item.speech.metrics.clarity_score)}/10,{" "}
              {String(item.speech.metrics.words_per_minute ?? "—")} WPM,{" "}
              {String(item.speech.metrics.filler_total)} filler words.
            </p>
          )}
        </section>
      ))}
    </div>
  );
}
