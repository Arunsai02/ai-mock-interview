"""LLM module — question generation + answer evaluation.

Two modes, same function signatures and Pydantic return shapes:

* Mock mode (default, no API key): questions come from a topic bank and
  answers are scored with heuristics. This keeps the demo runnable with
  zero setup and is the automatic fallback if a real LLM call fails.
* Real LLM mode: set LLM_PROVIDER=gemini|openai and LLM_API_KEY in
  backend/.env. Questions/evaluations come from the provider as
  structured JSON, validated with Pydantic before use (retry once on
  invalid JSON, then fall back to mock).
"""

import base64
import hashlib
import json
import logging
import math
import re

import httpx
from pydantic import BaseModel, Field, ValidationError

from . import matching
from .config import settings

logger = logging.getLogger(__name__)


class GeneratedQuestion(BaseModel):
    question_text: str
    topic: str
    expected_keywords: list[str] = Field(default_factory=list)
    ideal_answer_outline: str = ""


class EvaluationResult(BaseModel):
    """Structured evaluation output. A real LLM must return exactly this shape."""

    correctness: float = Field(ge=0, le=10)
    depth: float = Field(ge=0, le=10)
    clarity: float = Field(ge=0, le=10)
    examples: float = Field(ge=0, le=10)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    ideal_answer_outline: str = ""
    follow_up_question: str | None = None
    weak_topics: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Question bank: topic -> list of (question, expected keywords, ideal outline)
# ---------------------------------------------------------------------------
QUESTION_BANK: dict[str, list[tuple[str, list[str], str]]] = {
    "java": [
        (
            "Explain the difference between an interface and an abstract class in Java. When would you use each?",
            ["interface", "abstract", "multiple inheritance", "default method", "contract"],
            "Interface = contract, a class can implement many; abstract class = partial implementation with shared state, single inheritance. Use interface for capability, abstract class for shared base behaviour.",
        ),
        (
            "How does HashMap work internally in Java, and what happens when two keys have the same hash code?",
            ["hash", "bucket", "collision", "equals", "linked list", "tree", "load factor"],
            "Key's hashCode picks a bucket; collisions are stored in a linked list (treeified when long) and resolved with equals(). Resizing happens at the load factor threshold.",
        ),
        (
            "What is the difference between checked and unchecked exceptions in Java? Give an example of each.",
            ["checked", "unchecked", "compile", "runtime", "try", "throws"],
            "Checked exceptions are verified at compile time (IOException) and must be caught/declared; unchecked are RuntimeExceptions (NullPointerException) caused by programming errors.",
        ),
    ],
    "spring boot": [
        (
            "How does dependency injection work in Spring Boot, and why is constructor injection preferred?",
            ["dependency injection", "bean", "constructor", "ioc", "testable", "immutable"],
            "Spring's IoC container creates and wires beans. Constructor injection makes dependencies explicit, immutable and easy to mock in tests.",
        ),
        (
            "Explain how you would build a REST API endpoint in Spring Boot that creates a resource and returns proper status codes.",
            ["controller", "postmapping", "requestbody", "201", "validation", "service", "repository"],
            "@RestController -> @PostMapping with @Valid @RequestBody DTO -> service layer -> JPA repository; return 201 Created, 400 on validation errors, handle exceptions centrally.",
        ),
    ],
    "javascript": [
        (
            "Explain closures in JavaScript with a practical example.",
            ["closure", "scope", "inner function", "remember", "lexical"],
            "A closure is an inner function that remembers variables from its lexical scope even after the outer function returns — e.g. a counter factory or private state.",
        ),
        (
            "What is the event loop in JavaScript, and how do promises and setTimeout interact with it?",
            ["event loop", "call stack", "microtask", "macrotask", "promise", "queue"],
            "Synchronous code runs on the call stack; promise callbacks (microtasks) run before timers (macrotasks) when the stack empties.",
        ),
    ],
    "react": [
        (
            "Explain the difference between useState and useEffect, and a common mistake people make with useEffect dependencies.",
            ["usestate", "useeffect", "dependency", "render", "side effect", "stale"],
            "useState holds component state; useEffect runs side effects after render. Missing dependencies cause stale closures; extra dependencies cause loops.",
        ),
        (
            "How do you decide whether state should live in a component, be lifted up, or go into a global store?",
            ["lift", "props", "global", "context", "local", "shared"],
            "Keep state as local as possible; lift to the nearest common parent when siblings share it; use context/store only for truly global data like auth/theme.",
        ),
    ],
    "python": [
        (
            "What is the difference between a list and a tuple in Python, and when would you use each?",
            ["mutable", "immutable", "tuple", "list", "hashable"],
            "Lists are mutable, tuples immutable (and hashable if contents are). Use tuples for fixed records/dict keys, lists for changing collections.",
        ),
        (
            "Explain how Python decorators work and give a real use case.",
            ["decorator", "wrapper", "function", "functools", "wraps"],
            "A decorator wraps a function to add behaviour (logging, auth, timing) without changing its code; use functools.wraps to preserve metadata.",
        ),
    ],
    "sql": [
        (
            "Explain the difference between INNER JOIN and LEFT JOIN with an example.",
            ["inner join", "left join", "matching", "null", "rows"],
            "INNER JOIN returns only matching rows from both tables; LEFT JOIN returns all left rows, with NULLs where the right side has no match.",
        ),
        (
            "What is a database index, and what are its trade-offs?",
            ["index", "b-tree", "lookup", "insert", "storage", "slow"],
            "An index (usually B-tree) speeds up lookups/filters but costs storage and slows writes; index columns used in WHERE/JOIN, not everything.",
        ),
    ],
    "rest api": [
        (
            "What makes an API RESTful, and how do you handle errors and status codes?",
            ["stateless", "resource", "http", "status code", "get", "post", "idempotent"],
            "Resources identified by URLs, stateless requests, correct HTTP methods/status codes (200/201/400/401/404/500), consistent error body shape.",
        ),
    ],
    "data structures": [
        (
            "When would you use a hash map instead of an array, and what are the time complexities?",
            ["hash map", "o(1)", "lookup", "array", "index", "memory"],
            "Hash map gives average O(1) lookup by key vs O(n) array search; arrays win for ordered/indexed access and lower memory overhead.",
        ),
        (
            "Explain how a stack can be used to check for balanced parentheses.",
            ["stack", "push", "pop", "matching", "lifo"],
            "Push opening brackets; on a closing bracket, pop and check it matches; balanced if the stack is empty at the end. O(n) time.",
        ),
    ],
    "hr": [
        (
            "Tell me about yourself and why you are interested in this role.",
            ["project", "experience", "skill", "role", "learn"],
            "Present: who you are and current work. Past: key projects/skills with evidence. Future: why this role/company fits your goals. Keep it under 2 minutes.",
        ),
        (
            "Describe a difficult bug or problem you solved. How did you approach it?",
            ["problem", "debug", "approach", "result", "learn"],
            "Use STAR: Situation, Task, Action (your debugging steps), Result. Show a systematic approach, not luck.",
        ),
    ],
}

# Map free-text topic names the user types to question-bank keys.
TOPIC_ALIASES = {
    "spring": "spring boot",
    "springboot": "spring boot",
    "js": "javascript",
    "dsa": "data structures",
    "algorithms": "data structures",
    "mysql": "sql",
    "postgresql": "sql",
    "postgres": "sql",
    "database": "sql",
    "rest": "rest api",
    "api": "rest api",
    "apis": "rest api",
    "behavioral": "hr",
    "behavioural": "hr",
    "general": "hr",
}


def _bank_key(topic: str) -> str | None:
    key = topic.strip().lower()
    if key in QUESTION_BANK:
        return key
    return TOPIC_ALIASES.get(key)


def _mock_generate_questions(
    role: str,
    topics: list[str],
    difficulty: str,
    job_description: str | None,
    count: int,
    resume_text: str | None = None,
    missing_skills: list[str] | None = None,
) -> list[GeneratedQuestion]:
    """Mock mode: pick from the question bank for the requested topics
    (falling back to HR/general + role-based questions for unknown topics).
    Ignores job_description/resume_text — only the real LLM tailors to those.
    When resume-JD matching found missing skills, questions for those
    skills are interleaved first so practice targets the gap (step 6).
    """
    pool: list[GeneratedQuestion] = []
    for topic in topics:
        key = _bank_key(topic)
        if key:
            for text, keywords, outline in QUESTION_BANK[key]:
                pool.append(
                    GeneratedQuestion(
                        question_text=text,
                        topic=topic,
                        expected_keywords=keywords,
                        ideal_answer_outline=outline,
                    )
                )
        else:
            pool.append(
                GeneratedQuestion(
                    question_text=(
                        f"Explain the most important concepts in {topic} that a "
                        f"{role} should know, with an example from your experience."
                    ),
                    topic=topic,
                    expected_keywords=[topic.lower(), "example", "project"],
                    ideal_answer_outline=(
                        f"Cover the core {topic} concepts, how you have used them "
                        "in a project, and one trade-off or common mistake."
                    ),
                )
            )

    if not pool:
        for text, keywords, outline in QUESTION_BANK["hr"]:
            pool.append(
                GeneratedQuestion(
                    question_text=text,
                    topic="HR",
                    expected_keywords=keywords,
                    ideal_answer_outline=outline,
                )
            )

    if missing_skills:
        # Bias toward the skill gap: interleave missing-skill questions
        # first (bank questions when available, generic otherwise), then
        # the user's chosen topics. No rotation — order is the point.
        missing_pool = _mock_generate_questions(
            role,
            missing_skills,
            difficulty,
            None,
            max(count * 2, len(missing_skills) * 2),
        )
        ordered: list[GeneratedQuestion] = []
        seen_texts: set[str] = set()
        for index in range(max(len(missing_pool), len(pool))):
            for source in (missing_pool, pool):
                if index < len(source):
                    question = source[index]
                    if question.question_text not in seen_texts:
                        seen_texts.add(question.question_text)
                        ordered.append(question)
    else:
        # Deterministic rotation so different role/topic combos feel
        # different, without randomness making tests flaky.
        seed = int(
            hashlib.sha256(
                f"{role}|{','.join(topics)}|{difficulty}".encode()
            ).hexdigest(),
            16,
        )
        start = seed % len(pool)
        ordered = pool[start:] + pool[:start]

    questions: list[GeneratedQuestion] = []
    index = 0
    while len(questions) < count:
        questions.append(ordered[index % len(ordered)])
        index += 1
    return questions


_EXAMPLE_MARKERS = ["for example", "e.g.", "for instance", "in my project", "when i", "we built", "i used"]
_STRUCTURE_MARKERS = ["first", "second", "because", "however", "trade-off", "tradeoff", "on the other hand", "in summary", "depends"]


def _clamp(value: float) -> float:
    return round(max(1.0, min(10.0, value)), 1)


def _mock_evaluate_answer(
    question_text: str,
    topic: str,
    expected_keywords: list[str],
    ideal_answer_outline: str,
    answer_text: str,
) -> EvaluationResult:
    """Score one answer out of 10 on correctness/depth/clarity/examples.

    Mock mode: heuristic scoring based on keyword coverage, length,
    structure markers and concrete examples.
    """
    answer = answer_text.strip()
    lowered = answer.lower()
    words = re.findall(r"[a-z0-9+#.]+", lowered)
    word_count = len(words)
    sentences = [s for s in re.split(r"[.!?]+", answer) if s.strip()]

    matched = [kw for kw in expected_keywords if kw.lower() in lowered]
    missing = [kw for kw in expected_keywords if kw.lower() not in lowered]
    coverage = len(matched) / len(expected_keywords) if expected_keywords else 0.5

    has_example = any(marker in lowered for marker in _EXAMPLE_MARKERS)
    structure_hits = sum(1 for marker in _STRUCTURE_MARKERS if marker in lowered)

    correctness = _clamp(2 + coverage * 8)
    depth = _clamp(2 + min(word_count, 160) / 160 * 5 + coverage * 3)
    clarity = _clamp(
        3
        + (2 if len(sentences) >= 3 else len(sentences) * 0.5)
        + min(structure_hits, 3)
        + (1 if 40 <= word_count <= 220 else 0)
    )
    examples = _clamp(7.5 if has_example else 3.0 + (1 if word_count > 80 else 0))

    strengths: list[str] = []
    gaps: list[str] = []

    if coverage >= 0.6:
        strengths.append(f"Covered key {topic} concepts: {', '.join(matched[:4])}.")
    elif matched:
        strengths.append(f"Mentioned some relevant points: {', '.join(matched[:3])}.")
    if has_example:
        strengths.append("Gave a concrete example, which interviewers like.")
    if structure_hits >= 2:
        strengths.append("Answer was structured with clear reasoning.")
    if not strengths:
        strengths.append("Attempted the question — now build depth on the core concepts.")

    if missing:
        gaps.append(f"Missing key points: {', '.join(missing[:4])}.")
    if word_count < 40:
        gaps.append("Answer is too short — aim for 80-150 words with reasoning.")
    if not has_example:
        gaps.append("Add a concrete example from a project or real scenario.")
    if structure_hits == 0:
        gaps.append("Structure the answer: definition, how it works, example, trade-off.")

    average = (correctness + depth + clarity + examples) / 4
    weak_topics = [topic] if average < 6 else []

    return EvaluationResult(
        correctness=correctness,
        depth=depth,
        clarity=clarity,
        examples=examples,
        strengths=strengths,
        gaps=gaps,
        ideal_answer_outline=ideal_answer_outline,
        follow_up_question=None,
        weak_topics=weak_topics,
    )


# ---------------------------------------------------------------------------
# Real LLM integration (TODO step 1)
#
# Provider/key/model come from env: LLM_PROVIDER, LLM_API_KEY, LLM_MODEL.
# Supports Google Gemini and OpenAI over plain httpx (no vendor SDKs).
# The LLM must return structured JSON only; we parse + validate it with
# Pydantic, retry once on invalid JSON, and fall back to the mock above on
# ANY failure (missing key, network error, bad output) so the demo never
# breaks. Tests monkeypatch httpx.post to exercise this without a real key.
# ---------------------------------------------------------------------------

_DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini"}
_LLM_TIMEOUT_SECONDS = 30.0


class _QuestionsPayload(BaseModel):
    questions: list[GeneratedQuestion]


def llm_mode() -> str:
    """'gemini' / 'openai' when a real provider is configured, else 'mock'."""
    provider = (settings.llm_provider or "mock").strip().lower()
    if provider == "google":
        provider = "gemini"
    if provider in _DEFAULT_MODELS and settings.llm_api_key:
        return provider
    return "mock"


def _call_llm(prompt: str) -> str:
    """Send one prompt to the configured provider, return raw text.

    Raises on any HTTP/network/shape problem; callers fall back to mock.
    """
    provider = llm_mode()
    model = settings.llm_model or _DEFAULT_MODELS[provider]

    if provider == "gemini":
        response = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent",
            headers={
                "x-goog-api-key": settings.llm_api_key,
                "Content-Type": "application/json",
            },
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.4,
                    "responseMimeType": "application/json",
                },
            },
            timeout=_LLM_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    # OpenAI chat completions
    response = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "You are an expert interviewer. Reply with JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
        },
        timeout=_LLM_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _parse_json(text: str) -> dict:
    """Parse LLM text as a JSON object, tolerating ```json fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned)
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("LLM did not return a JSON object")
    return parsed


def _call_llm_json(prompt: str, model_cls):
    """Call the LLM, validate JSON against a Pydantic model, retry once."""
    last_error: Exception | None = None
    for _attempt in range(2):  # first try + one retry on invalid JSON
        try:
            return model_cls.model_validate(_parse_json(_call_llm(prompt)))
        except (ValueError, ValidationError) as exc:
            last_error = exc
            logger.warning("LLM returned invalid JSON, retrying once: %s", exc)
    raise ValueError(f"LLM returned invalid JSON twice: {last_error}")


def _real_generate_questions(
    role: str,
    topics: list[str],
    difficulty: str,
    job_description: str | None,
    count: int,
    resume_text: str | None = None,
    missing_skills: list[str] | None = None,
    language: str = "English",
) -> list[GeneratedQuestion]:
    prompt = f"""Generate exactly {count} mock interview questions as JSON only.
Write questions and outlines in {language}.

Role: {role}
Topics: {", ".join(topics) if topics else "general software engineering + HR"}
Difficulty: {difficulty}
Job description: {(job_description or "not provided")[:4000]}
Candidate resume (reference their projects/skills where relevant):
{(resume_text or "not provided")[:4000]}
Skills the job description asks for that are MISSING from the resume: {", ".join(missing_skills) if missing_skills else "none detected"}

Tailor questions to the role, topics, difficulty and job description.
Prioritise the missing skills above: at least half the questions should
probe those gaps (fundamentals first, then practical scenarios), so the
candidate practises exactly what this job needs that they have not shown.
Mix conceptual questions with practical/scenario ones. Each question needs
grading metadata (expected_keywords, ideal_answer_outline) that the
candidate will NOT see before answering.

Return JSON in exactly this shape:
{{"questions": [{{"question_text": "...", "topic": "...",
"expected_keywords": ["...", "..."], "ideal_answer_outline": "..."}}]}}"""
    payload = _call_llm_json(prompt, _QuestionsPayload)
    questions = [q for q in payload.questions if q.question_text.strip()]
    if len(questions) < count:
        raise ValueError(
            f"LLM returned {len(questions)} questions, expected {count}"
        )
    return questions[:count]


def _real_evaluate_answer(
    question_text: str,
    topic: str,
    expected_keywords: list[str],
    ideal_answer_outline: str,
    answer_text: str,
) -> EvaluationResult:
    prompt = f"""Evaluate this mock interview answer as JSON only.

Topic: {topic}
Question: {question_text}
Expected key points: {", ".join(expected_keywords) or "n/a"}
Ideal answer outline: {ideal_answer_outline or "n/a"}
Candidate answer: {answer_text}

Score each dimension 0-10 (one decimal allowed):
- correctness: are the technical claims right and complete?
- depth: reasoning, trade-offs, how-it-works detail
- clarity: structure and communication
- examples: concrete project/real-world examples

If the answer is shallow (average would be below 6, very short, or missing
core points), set follow_up_question to one probing follow-up question on
the same topic; otherwise set it to null. List weak_topics only if the
candidate clearly struggled with this topic.

Return JSON in exactly this shape:
{{"correctness": 0, "depth": 0, "clarity": 0, "examples": 0,
"strengths": ["..."], "gaps": ["..."], "ideal_answer_outline": "...",
"follow_up_question": null, "weak_topics": []}}"""
    result = _call_llm_json(prompt, EvaluationResult)
    # Guarantee a follow-up for shallow answers even if the LLM omitted one.
    average = (
        result.correctness + result.depth + result.clarity + result.examples
    ) / 4
    if average < 6 and not result.follow_up_question:
        result.follow_up_question = (
            f"Can you go deeper on {topic}? Walk me through a concrete "
            "example and the trade-offs involved."
        )
    if not result.ideal_answer_outline:
        result.ideal_answer_outline = ideal_answer_outline
    return result


# ---------------------------------------------------------------------------
# Public API — same signatures the rest of the app already uses.
# ---------------------------------------------------------------------------

def generate_questions(
    role: str,
    topics: list[str],
    difficulty: str,
    job_description: str | None,
    count: int,
    resume_text: str | None = None,
    missing_skills: list[str] | None = None,
    language: str = "English",
) -> list[GeneratedQuestion]:
    """Return `count` interview questions (real LLM if configured, else mock).

    ``missing_skills`` (resume-JD gap, step 6) biases question selection
    toward the skills the job wants that the resume does not show.
    """
    if llm_mode() != "mock":
        try:
            return _real_generate_questions(
                role,
                topics,
                difficulty,
                job_description,
                count,
                resume_text,
                missing_skills,
                language,
            )
        except Exception as exc:  # never break the demo on an LLM failure
            logger.warning("Real LLM question generation failed, using mock: %s", exc)
    return _mock_generate_questions(
        role, topics, difficulty, job_description, count, resume_text, missing_skills
    )


def evaluate_answer(
    question_text: str,
    topic: str,
    expected_keywords: list[str],
    ideal_answer_outline: str,
    answer_text: str,
) -> EvaluationResult:
    """Score one answer (real LLM if configured, else mock heuristics)."""
    if llm_mode() != "mock":
        try:
            return _real_evaluate_answer(
                question_text,
                topic,
                expected_keywords,
                ideal_answer_outline,
                answer_text,
            )
        except Exception as exc:  # never break the demo on an LLM failure
            logger.warning("Real LLM evaluation failed, using mock: %s", exc)
    return _mock_evaluate_answer(
        question_text, topic, expected_keywords, ideal_answer_outline, answer_text
    )


# ---------------------------------------------------------------------------
# Voice transcription (TODO step 5)
#
# Unlike question generation/evaluation there is no mock fallback here: a
# fake transcript would be worse than none. In mock mode (no API key) we
# raise TranscriptionUnavailable and the UI tells the user typing still
# works. Provider failures raise TranscriptionError with a user-safe
# message (no stack traces / provider internals leak to the client).
# Tests monkeypatch httpx.post, same as the LLM calls above.
# ---------------------------------------------------------------------------

_TRANSCRIBE_TIMEOUT_SECONDS = 60.0


class TranscriptionUnavailable(Exception):
    """No real provider configured — voice needs an API key (HTTP 503)."""


class TranscriptionError(Exception):
    """Provider call failed — user-safe message only (HTTP 502)."""


def _transcribe_openai(audio: bytes, filename: str, mime_type: str) -> str:
    model = settings.transcribe_model or "whisper-1"
    response = httpx.post(
        "https://api.openai.com/v1/audio/transcriptions",
        headers={"Authorization": f"Bearer {settings.llm_api_key}"},
        files={"file": (filename, audio, mime_type)},
        data={"model": model},
        timeout=_TRANSCRIBE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return str(response.json()["text"]).strip()


def _transcribe_gemini(audio: bytes, filename: str, mime_type: str) -> str:
    model = (
        settings.transcribe_model
        or settings.llm_model
        or _DEFAULT_MODELS["gemini"]
    )
    response = httpx.post(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent",
        headers={
            "x-goog-api-key": settings.llm_api_key,
            "Content-Type": "application/json",
        },
        json={
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                "Transcribe this mock-interview answer "
                                "verbatim. Return only the transcript text, "
                                "with no commentary, labels or timestamps."
                            )
                        },
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": base64.b64encode(audio).decode("ascii"),
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0},
        },
        timeout=_TRANSCRIBE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(part.get("text", "") for part in parts).strip()


def transcribe_audio(audio: bytes, filename: str, mime_type: str) -> str:
    """Transcribe recorded answer audio with the configured provider.

    Raises TranscriptionUnavailable in mock mode / without a key, and
    TranscriptionError (user-safe message) on any provider failure.
    """
    provider = llm_mode()
    if provider == "mock":
        raise TranscriptionUnavailable(
            "Voice transcription needs an API key: set LLM_PROVIDER to "
            "openai or gemini and LLM_API_KEY in backend/.env, then restart "
            "the backend. Typing your answer still works."
        )
    try:
        if provider == "openai":
            text = _transcribe_openai(audio, filename, mime_type)
        else:
            text = _transcribe_gemini(audio, filename, mime_type)
    except httpx.TimeoutException:
        logger.warning("Transcription timed out (provider=%s)", provider)
        raise TranscriptionError(
            "Transcription timed out — please try again, or type your answer."
        )
    except Exception as exc:  # HTTP errors, bad response shapes, network
        logger.warning("Transcription failed (provider=%s): %s", provider, exc)
        raise TranscriptionError(
            "Transcription failed — please try again, or type your answer."
        )
    if not text:
        raise TranscriptionError(
            "No speech was detected in that recording — please record again, "
            "or type your answer."
        )
    return text


# ---------------------------------------------------------------------------
# Embeddings for resume-JD matching (TODO step 6)
#
# embed_text() always returns a 768-dimensional, L2-normalised vector:
# * Real provider configured: OpenAI embeddings API (default model
#   text-embedding-3-small, `dimensions=768`) or Gemini embedContent
#   (default text-embedding-004, `outputDimensionality=768`), model
#   overridable via EMBEDDING_MODEL. Stored in a pgvector vector(768)
#   column on PostgreSQL (JSON text on SQLite — see models.EmbeddingVector).
# * Mock mode or ANY provider failure: a deterministic local fallback —
#   hashed term-frequency over word unigrams+bigrams. It is keyword
#   overlap, not true semantics, but it is stable, offline and free, so
#   matching works in the demo with no API key and never breaks.
# Dimension note: if EMBEDDING_MODEL is changed to a model that cannot
# emit 768 dims, vectors are truncated/zero-padded to 768 before storage
# so the pgvector column never rejects them; re-upload the resume and
# start new sessions after changing models so both sides use one model.
# Tests monkeypatch httpx.post, same as the LLM calls above.
# ---------------------------------------------------------------------------

EMBEDDING_DIMENSIONS = 768
_DEFAULT_EMBEDDING_MODELS = {
    "openai": "text-embedding-3-small",
    "gemini": "text-embedding-004",
}
_EMBEDDING_TIMEOUT_SECONDS = 30.0
_EMBEDDING_MAX_CHARS = 12000


def _normalise(vector: list[float]) -> list[float]:
    """Force exactly EMBEDDING_DIMENSIONS dims and unit length."""
    values = [float(v) for v in vector[:EMBEDDING_DIMENSIONS]]
    if len(values) < EMBEDDING_DIMENSIONS:
        values.extend([0.0] * (EMBEDDING_DIMENSIONS - len(values)))
    norm = math.sqrt(sum(v * v for v in values))
    if norm == 0:
        return values
    return [v / norm for v in values]


_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "for", "with", "on",
    "at", "by", "is", "are", "we", "you", "your", "our", "will", "be",
    "as", "from", "that", "this", "it", "have", "has", "experience",
    "required", "requirements", "looking", "candidate", "role", "work",
    "working", "team", "years", "year", "strong", "good", "knowledge",
}
_SKILL_TERMS = {
    term
    for skill, aliases in matching.SKILL_ALIASES.items()
    for term in [skill.lower(), *aliases]
}


def local_embedding(text: str) -> list[float]:
    """Deterministic offline fallback embedding (hashed TF, 768 dims).

    Same text always gives the same vector; texts sharing vocabulary get
    positive cosine similarity. Stopwords are dropped and known skill
    terms are up-weighted so resume-JD overlap dominates the score.
    Not semantic — documented as a fallback.
    """
    tokens = [
        token
        for token in re.findall(r"[a-z0-9+#.]+", (text or "").lower())
        if token not in _STOPWORDS
    ]
    features = list(tokens)
    features.extend(
        f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)
    )
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for feature in features:
        digest = hashlib.sha256(feature.encode()).digest()
        index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS
        # Signed hashing reduces collision bias; bigrams weigh less,
        # recognised skill terms weigh more.
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        weight = 0.5 if " " in feature else 1.0
        if feature in _SKILL_TERMS:
            weight *= 3.0
        vector[index] += sign * weight
    return _normalise(vector)


def _embed_openai(text: str) -> list[float]:
    model = settings.embedding_model or _DEFAULT_EMBEDDING_MODELS["openai"]
    response = httpx.post(
        "https://api.openai.com/v1/embeddings",
        headers={
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "input": text[:_EMBEDDING_MAX_CHARS],
            "dimensions": EMBEDDING_DIMENSIONS,
        },
        timeout=_EMBEDDING_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return [float(v) for v in response.json()["data"][0]["embedding"]]


def _embed_gemini(text: str) -> list[float]:
    model = settings.embedding_model or _DEFAULT_EMBEDDING_MODELS["gemini"]
    response = httpx.post(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:embedContent",
        headers={
            "x-goog-api-key": settings.llm_api_key,
            "Content-Type": "application/json",
        },
        json={
            "model": f"models/{model}",
            "content": {"parts": [{"text": text[:_EMBEDDING_MAX_CHARS]}]},
            "outputDimensionality": EMBEDDING_DIMENSIONS,
        },
        timeout=_EMBEDDING_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return [float(v) for v in response.json()["embedding"]["values"]]


def embed_text(text: str) -> list[float]:
    """Embed text at 768 dims; real provider if configured, else fallback.

    Never raises: matching must keep working in mock mode and survive
    provider outages, exactly like question generation.
    """
    cleaned = (text or "").strip()
    provider = llm_mode()
    if provider != "mock" and cleaned:
        try:
            if provider == "openai":
                return _normalise(_embed_openai(cleaned))
            return _normalise(_embed_gemini(cleaned))
        except Exception as exc:  # network, HTTP, bad shape — fall back
            logger.warning(
                "Embedding call failed (provider=%s), using local fallback: %s",
                provider,
                exc,
            )
    return local_embedding(cleaned)
