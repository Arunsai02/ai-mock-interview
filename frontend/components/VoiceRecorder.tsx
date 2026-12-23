"use client";

// Voice answers (TODO step 5): record with the browser MediaRecorder,
// upload to POST /transcribe, and hand the transcript to the parent so it
// lands in the answer textarea for editing before submit. Typing always
// remains available — including when the mic is denied, the browser does
// not support recording, or the backend has no API key (mock mode 503).
//
// Note: getUserMedia only works in secure contexts (HTTPS or localhost).

import { useEffect, useRef, useState } from "react";

import { api, type SpeechMeta } from "@/lib/api";

type RecorderState = "idle" | "recording" | "transcribing";

const MIME_CANDIDATES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/mp4",
  "audio/ogg;codecs=opus",
  "audio/ogg",
];

function formatTime(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export default function VoiceRecorder({
  onTranscript,
  disabled = false,
}: {
  // meta carries recording duration + pause stats for speech analysis
  // (Phase 4); audio itself is never stored.
  onTranscript: (text: string, meta?: SpeechMeta) => void;
  disabled?: boolean;
}) {
  const [state, setState] = useState<RecorderState>("idle");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [lastBlob, setLastBlob] = useState<Blob | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioUrlRef = useRef<string | null>(null);
  const startedAtRef = useRef<number>(0);
  const pauseStatsRef = useRef({ pauseCount: 0, longestPauseSeconds: 0 });
  const silenceTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);

  const supported =
    typeof window !== "undefined" &&
    typeof MediaRecorder !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia);

  // Recording timer.
  useEffect(() => {
    if (state !== "recording") return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [state]);

  // Clean up mic tracks + object URL if the component unmounts mid-record.
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((track) => track.stop());
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
    };
  }, []);

  async function transcribe(blob: Blob) {
    setState("transcribing");
    setError(null);
    try {
      const result = await api.transcribeAudio(blob);
      onTranscript(result.text, {
        durationSeconds: Math.max(
          1,
          Math.round((Date.now() - startedAtRef.current) / 1000),
        ),
        pauseCount: pauseStatsRef.current.pauseCount,
        longestPauseSeconds: pauseStatsRef.current.longestPauseSeconds,
      });
      setState("idle");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Transcription failed — please try again, or type your answer.",
      );
      setState("idle");
    }
  }

  async function startRecording() {
    setError(null);
    if (!supported) {
      setError(
        "Voice recording is not supported in this browser — please type your answer.",
      );
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError(
        "Microphone permission was denied. Allow microphone access in your browser, or type your answer.",
      );
      return;
    }
    streamRef.current = stream;
    chunksRef.current = [];

    const mimeType = MIME_CANDIDATES.find((candidate) =>
      MediaRecorder.isTypeSupported(candidate),
    );
    const recorder = new MediaRecorder(
      stream,
      mimeType ? { mimeType } : undefined,
    );
    recorderRef.current = recorder;

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) chunksRef.current.push(event.data);
    };
    recorder.onstop = () => {
      stream.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      const blob = new Blob(chunksRef.current, {
        type: recorder.mimeType || "audio/webm",
      });
      setLastBlob(blob);
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
      const url = URL.createObjectURL(blob);
      audioUrlRef.current = url;
      setAudioUrl(url);
      void transcribe(blob);
    };

    setSeconds(0);
    startedAtRef.current = Date.now();
    pauseStatsRef.current = { pauseCount: 0, longestPauseSeconds: 0 };
    recorder.start();
    setState("recording");
    startSilenceDetection(stream);
  }

  function stopRecording() {
    stopSilenceDetection();
    recorderRef.current?.stop();
  }

  // Pause detection (Phase 4): sample mic volume via WebAudio; silence
  // longer than ~0.8s counts as a pause. Best-effort — if WebAudio is
  // unavailable, pause stats simply stay at zero.
  function startSilenceDetection(stream: MediaStream) {
    try {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext })
          .webkitAudioContext;
      if (!AudioCtx) return;
      const context = new AudioCtx();
      audioContextRef.current = context;
      const source = context.createMediaStreamSource(stream);
      const analyser = context.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      let silentSince: number | null = null;
      silenceTimerRef.current = setInterval(() => {
        analyser.getByteTimeDomainData(data);
        let sum = 0;
        for (const value of data) {
          const centred = (value - 128) / 128;
          sum += centred * centred;
        }
        const rms = Math.sqrt(sum / data.length);
        const now = Date.now();
        if (rms < 0.02) {
          if (silentSince === null) silentSince = now;
        } else if (silentSince !== null) {
          const pauseSeconds = (now - silentSince) / 1000;
          if (pauseSeconds >= 0.8) {
            pauseStatsRef.current.pauseCount += 1;
            pauseStatsRef.current.longestPauseSeconds = Math.max(
              pauseStatsRef.current.longestPauseSeconds,
              Math.round(pauseSeconds * 10) / 10,
            );
          }
          silentSince = null;
        }
      }, 200);
    } catch {
      // Pause stats are optional; recording continues without them.
    }
  }

  function stopSilenceDetection() {
    if (silenceTimerRef.current) clearInterval(silenceTimerRef.current);
    silenceTimerRef.current = null;
    void audioContextRef.current?.close().catch(() => undefined);
    audioContextRef.current = null;
  }

  return (
    <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
      <div className="flex flex-wrap items-center gap-3">
        {state !== "recording" ? (
          <button
            type="button"
            onClick={startRecording}
            disabled={disabled || state === "transcribing"}
            className="rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            🎙 Record voice answer
          </button>
        ) : (
          <button
            type="button"
            onClick={stopRecording}
            className="rounded-md bg-red-600 px-3 py-2 text-sm font-medium text-white hover:bg-red-500"
          >
            ⏹ Stop recording
          </button>
        )}

        {state === "recording" && (
          <span className="text-sm font-medium text-red-600" aria-live="polite">
            ● Recording {formatTime(seconds)}
          </span>
        )}
        {state === "transcribing" && (
          <span className="text-sm text-slate-600" aria-live="polite">
            Transcribing…
          </span>
        )}
        {state === "idle" && !error && (
          <span className="text-xs text-slate-500">
            Speak your answer — the transcript appears in the box below so you
            can edit it before submitting. Or just type.
          </span>
        )}
      </div>

      {audioUrl && state !== "recording" && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <audio controls src={audioUrl} className="h-9" aria-label="Your recording" />
          {error && lastBlob && (
            <button
              type="button"
              onClick={() => void transcribe(lastBlob)}
              disabled={disabled}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100 disabled:opacity-50"
            >
              Retry transcription
            </button>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="mt-2 text-sm text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
