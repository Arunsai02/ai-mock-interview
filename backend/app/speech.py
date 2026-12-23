"""Advanced Speech and Communication Analysis (ROADMAP Phase 4).

Metrics are computed from the transcript + recording metadata supplied
by the browser (duration, pause count/longest pause from silence
detection in VoiceRecorder). Audio itself is never stored. Heuristic
analysis always works; a configured LLM adds communication coaching.
"""

import logging
import re
from collections import Counter

from pydantic import BaseModel, Field

from . import llm

logger = logging.getLogger(__name__)

FILLER_WORDS = [
    "um", "uh", "erm", "hmm", "like", "you know", "basically", "actually",
    "literally", "sort of", "kind of", "i mean", "so yeah", "right",
]
STRUCTURE_MARKERS = [
    "first", "second", "third", "finally", "because", "however",
    "for example", "in my project", "trade-off", "tradeoff", "in summary",
    "on the other hand", "as a result",
]


class _SpeechCoaching(BaseModel):
    suggestions: list[str] = Field(default_factory=list)
    clarity_note: str = ""


def analyze_speech(
    transcript: str,
    duration_seconds: float | None = None,
    pause_count: int | None = None,
    longest_pause_seconds: float | None = None,
) -> dict:
    text = transcript.strip()
    lowered = text.lower()
    words = re.findall(r"[a-z0-9+#']+", lowered)
    word_count = len(words)
    sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]

    filler_counts: Counter[str] = Counter()
    for filler in FILLER_WORDS:
        hits = len(re.findall(rf"\b{re.escape(filler)}\b", lowered))
        if hits:
            filler_counts[filler] = hits
    filler_total = sum(filler_counts.values())

    # Repeated words (immediate repeats like "the the") + repeated phrases.
    immediate_repeats = [
        words[i] for i in range(1, word_count) if words[i] == words[i - 1]
    ]
    bigrams = Counter(
        f"{words[i]} {words[i + 1]}" for i in range(word_count - 1)
    )
    repeated_phrases = [
        {"phrase": phrase, "count": count}
        for phrase, count in bigrams.most_common(5) if count >= 3
    ]

    wpm = None
    if duration_seconds and duration_seconds > 0:
        wpm = round(word_count / (duration_seconds / 60), 1)

    structure_hits = [m for m in STRUCTURE_MARKERS if m in lowered]
    avg_sentence_len = round(word_count / len(sentences), 1) if sentences else word_count

    # Clarity/structure score 0-10 (heuristic).
    clarity = 5.0
    clarity += min(len(structure_hits), 4) * 0.75
    clarity += 1.0 if 40 <= word_count <= 220 else 0
    clarity += 0.5 if 8 <= avg_sentence_len <= 25 else 0
    if word_count:
        clarity -= min(filler_total / word_count * 20, 3)
    clarity -= min(len(immediate_repeats), 3) * 0.5
    if wpm is not None and not (110 <= wpm <= 170):
        clarity -= 1.0
    clarity = round(max(1.0, min(10.0, clarity)), 1)

    metrics = {
        "word_count": word_count,
        "sentence_count": len(sentences),
        "average_sentence_length": avg_sentence_len,
        "words_per_minute": wpm,
        "pace": (
            None if wpm is None
            else "slow" if wpm < 110 else "fast" if wpm > 170 else "good"
        ),
        "filler_total": filler_total,
        "filler_words": dict(filler_counts.most_common()),
        "filler_rate_percent": round(filler_total / word_count * 100, 1) if word_count else 0,
        "pause_count": pause_count,
        "longest_pause_seconds": longest_pause_seconds,
        "immediate_repeats": immediate_repeats[:10],
        "repeated_phrases": repeated_phrases,
        "structure_markers": structure_hits,
        "clarity_score": clarity,
    }

    suggestions: list[str] = []
    if filler_total >= 3:
        top = ", ".join(f"'{w}' x{c}" for w, c in filler_counts.most_common(3))
        suggestions.append(f"Reduce filler words ({top}). Pause silently instead of saying them.")
    if wpm is not None and wpm > 170:
        suggestions.append(f"You spoke at {wpm} WPM — slow down to 120-150 WPM so interviewers can follow.")
    if wpm is not None and wpm < 110 and word_count >= 30:
        suggestions.append(f"You spoke at {wpm} WPM — a little faster (120-150 WPM) sounds more confident.")
    if pause_count is not None and duration_seconds and pause_count > max(3, duration_seconds / 15):
        suggestions.append("Many long pauses detected — structure the answer first (definition → example → trade-off) to keep flow.")
    if immediate_repeats:
        suggestions.append(f"You repeated words ({', '.join(sorted(set(immediate_repeats))[:4])}) — slow down slightly at sentence starts.")
    if repeated_phrases:
        suggestions.append(f"Repeated phrase '{repeated_phrases[0]['phrase']}' x{repeated_phrases[0]['count']} — vary your wording.")
    if len(structure_hits) < 2:
        suggestions.append("Add structure markers: 'First…', 'For example…', 'However…', 'In summary…'.")
    if word_count < 40:
        suggestions.append("Answer is short — aim for 80-150 words (about 45-75 seconds spoken).")
    if avg_sentence_len > 30:
        suggestions.append("Sentences are very long — split them so each sentence carries one idea.")
    if not suggestions:
        suggestions.append("Clear delivery. Keep this pace and structure, and add a concrete project example.")

    source = "heuristic"
    if llm.llm_mode() != "mock":
        try:
            prompt = f"""Coach this spoken mock-interview answer as JSON only.
Transcript: {text[:6000]}
Metrics: {metrics}
Give 2-4 specific, actionable communication suggestions (pace, fillers,
structure, clarity). Do not rewrite the whole answer.
Return JSON exactly: {{"suggestions": ["..."], "clarity_note": "..."}}"""
            coaching = llm._call_llm_json(prompt, _SpeechCoaching)
            if coaching.suggestions:
                suggestions = coaching.suggestions + suggestions[:2]
                if coaching.clarity_note:
                    metrics["clarity_note"] = coaching.clarity_note
                source = "llm"
        except Exception as exc:
            logger.warning("LLM speech coaching failed, using heuristic: %s", exc)

    return {"metrics": metrics, "suggestions": suggestions, "source": source}
