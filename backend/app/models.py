"""Database models: users, interview sessions, questions, answers."""

import json
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator

from .database import Base

# Embedding vectors are always 768-dimensional (llm.EMBEDDING_DIMENSIONS):
# OpenAI text-embedding-3-small and Gemini text-embedding-004 both support
# requesting 768 output dimensions, and the local fallback produces 768 too.
EMBEDDING_DIMENSIONS = 768

try:  # pgvector is in requirements.txt; stay importable before pip install.
    from pgvector.sqlalchemy import Vector
except ImportError:  # pragma: no cover - only before `pip install -r requirements.txt`
    Vector = None  # type: ignore[assignment]


class EmbeddingVector(TypeDecorator):
    """768-dim embedding that works on both PostgreSQL and SQLite.

    PostgreSQL (Neon): a real pgvector ``vector(768)`` column (migration
    0003 enables the extension), so similarity search can move into SQL
    later. SQLite (local dev/tests): the same list[float] stored as JSON
    text. Application code always sees ``list[float] | None``.
    """

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and Vector is not None:
            return dialect.type_descriptor(Vector(EMBEDDING_DIMENSIONS))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        values = [float(v) for v in value]
        if dialect.name == "postgresql" and Vector is not None:
            return values
        return json.dumps(values)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            try:
                return [float(v) for v in json.loads(value)]
            except (ValueError, TypeError):
                return None
        # pgvector returns a list (or numpy array) of floats.
        return [float(v) for v in value]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    # Extracted resume text (TODO step 4). Raw PDF is never stored.
    resume_text = Column(Text, nullable=True)
    # Embedding of resume_text for resume-JD matching (TODO step 6).
    # pgvector vector(768) on PostgreSQL, JSON text on SQLite.
    resume_embedding = Column(EmbeddingVector, nullable=True)
    # Phase 10: admin dashboard access + multilingual preference.
    is_admin = Column(Boolean, nullable=False, default=False, server_default="0")
    preferred_language = Column(String(40), nullable=False, default="English", server_default="English")
    created_at = Column(DateTime, default=utcnow)

    sessions = relationship(
        "InterviewSession", back_populates="user", cascade="all, delete-orphan"
    )
    coding_sessions = relationship(
        "CodingSession", back_populates="user", cascade="all, delete-orphan"
    )
    learning_roadmaps = relationship(
        "LearningRoadmap", back_populates="user", cascade="all, delete-orphan"
    )
    ats_analyses = relationship(
        "AtsAnalysis", back_populates="user", cascade="all, delete-orphan"
    )
    speech_analyses = relationship(
        "SpeechAnalysis", back_populates="user", cascade="all, delete-orphan"
    )
    bookmarks = relationship(
        "Bookmark", back_populates="user", cascade="all, delete-orphan"
    )
    reminders = relationship(
        "Reminder", back_populates="user", cascade="all, delete-orphan"
    )


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(160), nullable=False)
    topics_json = Column(Text, nullable=False, default="[]")
    difficulty = Column(String(20), nullable=False, default="medium")
    # Phase 10 multilingual interviews (question/feedback language).
    language = Column(String(40), nullable=False, default="English", server_default="English")
    job_description = Column(Text, nullable=True)
    # Resume-JD matching (TODO step 6). All nullable/empty when the user
    # has no resume on file or pasted no job description.
    job_description_embedding = Column(EmbeddingVector, nullable=True)
    match_score = Column(Float, nullable=True)  # cosine similarity, 0-100
    matched_skills_json = Column(Text, nullable=False, default="[]", server_default="[]")
    missing_skills_json = Column(Text, nullable=False, default="[]", server_default="[]")
    status = Column(String(20), nullable=False, default="in_progress")  # in_progress | completed
    overall_score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="sessions")
    questions = relationship(
        "Question",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="Question.order_index",
    )

    @property
    def topics(self) -> list[str]:
        return json.loads(self.topics_json or "[]")

    @topics.setter
    def topics(self, value: list[str]) -> None:
        self.topics_json = json.dumps(value)

    @property
    def matched_skills(self) -> list[str]:
        return json.loads(self.matched_skills_json or "[]")

    @matched_skills.setter
    def matched_skills(self, value: list[str]) -> None:
        self.matched_skills_json = json.dumps(value)

    @property
    def missing_skills(self) -> list[str]:
        return json.loads(self.missing_skills_json or "[]")

    @missing_skills.setter
    def missing_skills(self, value: list[str]) -> None:
        self.missing_skills_json = json.dumps(value)


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer, ForeignKey("interview_sessions.id"), nullable=False, index=True
    )
    question_text = Column(Text, nullable=False)
    topic = Column(String(120), nullable=False)
    order_index = Column(Integer, nullable=False)
    is_follow_up = Column(Boolean, nullable=False, default=False)
    # Internal grading metadata from the (mock) LLM. Never sent to the
    # frontend before the user answers — see schemas.QuestionOut.
    expected_keywords_json = Column(Text, nullable=False, default="[]")
    ideal_answer_outline = Column(Text, nullable=False, default="")

    session = relationship("InterviewSession", back_populates="questions")
    answer = relationship(
        "Answer", back_populates="question", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def expected_keywords(self) -> list[str]:
        return json.loads(self.expected_keywords_json or "[]")

    @expected_keywords.setter
    def expected_keywords(self, value: list[str]) -> None:
        self.expected_keywords_json = json.dumps(value)


class Answer(Base):
    __tablename__ = "answers"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(
        Integer, ForeignKey("questions.id"), unique=True, nullable=False, index=True
    )
    answer_text = Column(Text, nullable=False)
    correctness = Column(Float, nullable=False)
    depth = Column(Float, nullable=False)
    clarity = Column(Float, nullable=False)
    examples = Column(Float, nullable=False)
    strengths_json = Column(Text, nullable=False, default="[]")
    gaps_json = Column(Text, nullable=False, default="[]")
    weak_topics_json = Column(Text, nullable=False, default="[]")
    ideal_answer_outline = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, default=utcnow)

    question = relationship("Question", back_populates="answer")

    @property
    def average_score(self) -> float:
        return round(
            (self.correctness + self.depth + self.clarity + self.examples) / 4, 2
        )

    @property
    def strengths(self) -> list[str]:
        return json.loads(self.strengths_json or "[]")

    @strengths.setter
    def strengths(self, value: list[str]) -> None:
        self.strengths_json = json.dumps(value)

    @property
    def gaps(self) -> list[str]:
        return json.loads(self.gaps_json or "[]")

    @gaps.setter
    def gaps(self, value: list[str]) -> None:
        self.gaps_json = json.dumps(value)

    @property
    def weak_topics(self) -> list[str]:
        return json.loads(self.weak_topics_json or "[]")

    @weak_topics.setter
    def weak_topics(self, value: list[str]) -> None:
        self.weak_topics_json = json.dumps(value)


# ---------------------------------------------------------------------------
# Coding Interview Mode (ROADMAP Phase 1)
# ---------------------------------------------------------------------------

def _json_property(column: str, default):
    """Property accessor for a JSON-in-Text column (same pattern as above)."""

    def getter(self):
        raw = getattr(self, column)
        if not raw:
            return default() if callable(default) else default
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return default() if callable(default) else default

    def setter(self, value) -> None:
        setattr(self, column, json.dumps(value))

    return property(getter, setter)


class CodingSession(Base):
    __tablename__ = "coding_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(160), nullable=False)
    skills_json = Column(Text, nullable=False, default="[]", server_default="[]")
    language = Column(String(20), nullable=False, default="java")
    difficulty = Column(String(20), nullable=False, default="easy")
    # in_progress | completed (completed = a submission passed every test)
    status = Column(String(20), nullable=False, default="in_progress")
    hints_revealed = Column(Integer, nullable=False, default=0, server_default="0")
    best_passed = Column(Integer, nullable=True)
    best_total = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="coding_sessions")
    question = relationship(
        "CodingQuestion",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )
    attempts = relationship(
        "CodingAttempt",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="CodingAttempt.id",
    )

    skills = _json_property("skills_json", list)


class CodingQuestion(Base):
    __tablename__ = "coding_questions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer,
        ForeignKey("coding_sessions.id"),
        unique=True,
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    topic = Column(String(120), nullable=False, default="")
    description = Column(Text, nullable=False)
    examples_json = Column(Text, nullable=False, default="[]", server_default="[]")
    constraints_json = Column(Text, nullable=False, default="[]", server_default="[]")
    # {"java": "...", "python": "...", "javascript": "...", "cpp": "..."}
    starter_code_json = Column(Text, nullable=False, default="{}", server_default="{}")
    # [{"stdin": "...", "expected_stdout": "..."}] — stdin/stdout problems.
    test_cases_json = Column(Text, nullable=False, default="[]", server_default="[]")
    hints_json = Column(Text, nullable=False, default="[]", server_default="[]")
    expected_time_complexity = Column(String(120), nullable=False, default="")
    expected_space_complexity = Column(String(120), nullable=False, default="")
    source = Column(String(20), nullable=False, default="mock")  # mock | llm
    created_at = Column(DateTime, default=utcnow)

    session = relationship("CodingSession", back_populates="question")

    examples = _json_property("examples_json", list)
    constraints = _json_property("constraints_json", list)
    starter_code = _json_property("starter_code_json", dict)
    test_cases = _json_property("test_cases_json", list)
    hints = _json_property("hints_json", list)


class CodingAttempt(Base):
    __tablename__ = "coding_attempts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer, ForeignKey("coding_sessions.id"), nullable=False, index=True
    )
    kind = Column(String(10), nullable=False)  # run | submit
    language = Column(String(20), nullable=False)
    code = Column(Text, nullable=False)
    custom_input = Column(Text, nullable=True)
    # Per-test results: [{stdin, expected_stdout, stdout, stderr,
    # compile_output, status, passed, time_seconds, memory_kb}]
    results_json = Column(Text, nullable=False, default="[]", server_default="[]")
    passed_count = Column(Integer, nullable=True)
    total_count = Column(Integer, nullable=True)
    # Feedback dict (scores/strengths/gaps/source) on submit, else null.
    feedback_json = Column(Text, nullable=True)
    hints_used = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=utcnow)

    session = relationship("CodingSession", back_populates="attempts")

    results = _json_property("results_json", list)
    feedback = _json_property("feedback_json", lambda: None)


# ---------------------------------------------------------------------------
# Personalized Learning Roadmap (ROADMAP Phase 2)
# ---------------------------------------------------------------------------

class LearningRoadmap(Base):
    __tablename__ = "learning_roadmaps"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    duration_days = Column(Integer, nullable=False, default=7)  # 7 | 30
    weak_topics_json = Column(Text, nullable=False, default="[]", server_default="[]")
    summary = Column(Text, nullable=False, default="", server_default="")
    source = Column(String(20), nullable=False, default="heuristic")  # heuristic | llm
    based_on_sessions = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="learning_roadmaps")
    tasks = relationship(
        "RoadmapTask", back_populates="roadmap",
        cascade="all, delete-orphan", order_by="RoadmapTask.day_number, RoadmapTask.id",
    )

    weak_topics = _json_property("weak_topics_json", list)


class RoadmapTask(Base):
    __tablename__ = "roadmap_tasks"

    id = Column(Integer, primary_key=True, index=True)
    roadmap_id = Column(
        Integer, ForeignKey("learning_roadmaps.id"), nullable=False, index=True
    )
    day_number = Column(Integer, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False, default="", server_default="")
    topic = Column(String(120), nullable=False, default="", server_default="")
    practice = Column(Text, nullable=False, default="", server_default="")
    completed = Column(Boolean, nullable=False, default=False, server_default="0")
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    roadmap = relationship("LearningRoadmap", back_populates="tasks")


# ---------------------------------------------------------------------------
# ATS Resume Analyzer (ROADMAP Phase 3)
# ---------------------------------------------------------------------------

class AtsAnalysis(Base):
    __tablename__ = "ats_analyses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    resume_source = Column(String(20), nullable=False, default="pasted")  # saved|pasted|upload
    # {skills, education, experience, projects, sections_present,
    #  missing_sections, weak_bullets, vague_bullets, contact:{email,phone,links}}
    extracted_json = Column(Text, nullable=False, default="{}", server_default="{}")
    ats_score = Column(Float, nullable=False, default=0)
    # [{title, score, matched_skills, missing_skills, keyword_coverage}]
    jd_results_json = Column(Text, nullable=False, default="[]", server_default="[]")
    suggestions_json = Column(Text, nullable=False, default="[]", server_default="[]")
    improved_bullets_json = Column(Text, nullable=False, default="[]", server_default="[]")
    source = Column(String(20), nullable=False, default="heuristic")
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="ats_analyses")

    extracted = _json_property("extracted_json", dict)
    jd_results = _json_property("jd_results_json", list)
    suggestions = _json_property("suggestions_json", list)
    improved_bullets = _json_property("improved_bullets_json", list)


# ---------------------------------------------------------------------------
# Advanced Speech Analysis (ROADMAP Phase 4). Audio is never stored.
# ---------------------------------------------------------------------------

class SpeechAnalysis(Base):
    __tablename__ = "speech_analyses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=True, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=True, index=True)
    transcript = Column(Text, nullable=False)
    duration_seconds = Column(Float, nullable=True)
    metrics_json = Column(Text, nullable=False, default="{}", server_default="{}")
    suggestions_json = Column(Text, nullable=False, default="[]", server_default="[]")
    source = Column(String(20), nullable=False, default="heuristic")
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="speech_analyses")

    metrics = _json_property("metrics_json", dict)
    suggestions = _json_property("suggestions_json", list)


# ---------------------------------------------------------------------------
# RAG-Based Interview Question Bank (ROADMAP Phase 6)
# Embeddings: pgvector vector(768) on PostgreSQL, JSON text on SQLite
# (same EmbeddingVector type as resume-JD matching).
# ---------------------------------------------------------------------------

class BankQuestion(Base):
    __tablename__ = "bank_questions"

    id = Column(Integer, primary_key=True, index=True)
    # Technical | HR | Behavioral | Coding
    category = Column(String(30), nullable=False, index=True)
    topic = Column(String(120), nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    answer_outline = Column(Text, nullable=False, default="", server_default="")
    explanation = Column(Text, nullable=False, default="", server_default="")
    expected_keywords_json = Column(Text, nullable=False, default="[]", server_default="[]")
    difficulty = Column(String(20), nullable=False, default="medium", server_default="medium")
    skill_tags_json = Column(Text, nullable=False, default="[]", server_default="[]")
    embedding = Column(EmbeddingVector, nullable=True)
    source = Column(String(20), nullable=False, default="seed", server_default="seed")
    # Null = shared seed question; set = user-added (visible to that user).
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=utcnow)

    expected_keywords = _json_property("expected_keywords_json", list)
    skill_tags = _json_property("skill_tags_json", list)


# ---------------------------------------------------------------------------
# Additional Features (ROADMAP Phase 10)
# ---------------------------------------------------------------------------

class Bookmark(Base):
    __tablename__ = "bookmarks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    bank_question_id = Column(Integer, ForeignKey("bank_questions.id"), nullable=True, index=True)
    question_text = Column(Text, nullable=False)
    topic = Column(String(120), nullable=False, default="", server_default="")
    category = Column(String(30), nullable=False, default="Technical", server_default="Technical")
    note = Column(Text, nullable=False, default="", server_default="")
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="bookmarks")


class DailyChallengeCompletion(Base):
    __tablename__ = "daily_challenge_completions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    challenge_date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    challenge_key = Column(String(120), nullable=False)
    completed_at = Column(DateTime, default=utcnow)


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False, default="", server_default="")
    remind_at = Column(DateTime, nullable=False)
    channel = Column(String(20), nullable=False, default="in_app", server_default="in_app")
    status = Column(String(20), nullable=False, default="pending", server_default="pending")
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="reminders")
