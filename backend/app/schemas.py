"""Pydantic request/response schemas for the API."""

from datetime import datetime

import re

from pydantic import BaseModel, Field, field_validator

# NOTE: pydantic's EmailStr needs the email-validator package. To keep the
# base install light we validate email format with a simple pattern instead.

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value):
        raise ValueError("Invalid email address")
    return value


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str
    password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _validate_email(value)


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _validate_email(value)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    has_resume: bool = False
    is_admin: bool = False
    preferred_language: str = "English"


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CreateSessionRequest(BaseModel):
    role: str = Field(min_length=1, max_length=160)
    topics: list[str] = Field(default_factory=list)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    job_description: str | None = None
    num_questions: int = Field(default=5, ge=1, le=15)
    language: str = Field(default="English", max_length=40)


class AnswerOut(BaseModel):
    id: int
    answer_text: str
    correctness: float
    depth: float
    clarity: float
    examples: float
    average_score: float
    strengths: list[str]
    gaps: list[str]
    weak_topics: list[str]
    ideal_answer_outline: str


class QuestionOut(BaseModel):
    """Question as sent to the frontend. Grading metadata stays server-side."""

    id: int
    question_text: str
    topic: str
    order_index: int
    is_follow_up: bool
    answer: AnswerOut | None = None


class SessionSummary(BaseModel):
    id: int
    role: str
    topics: list[str]
    difficulty: str
    status: str
    overall_score: float | None
    total_questions: int
    answered_questions: int
    created_at: datetime
    completed_at: datetime | None
    # Resume-JD matching (TODO step 6). match_score is cosine similarity
    # as 0-100; null/empty when no resume or no job description.
    match_score: float | None = None
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)


class SessionDetail(SessionSummary):
    job_description: str | None
    questions: list[QuestionOut]
    current_question: QuestionOut | None
    weak_topics: list[str]


class SubmitAnswerRequest(BaseModel):
    question_id: int
    answer_text: str = Field(min_length=1, max_length=10000)


class SubmitAnswerResponse(BaseModel):
    evaluation: AnswerOut
    # Set when a follow-up question was inserted as the next question.
    follow_up_question: str | None = None
    session_status: str
    overall_score: float | None
    next_question: QuestionOut | None
    answered_questions: int
    total_questions: int


class DashboardResponse(BaseModel):
    total_sessions: int
    completed_sessions: int
    average_score: float | None
    recent_scores: list[dict]
    weak_topics: list[dict]
    # Additive (TODO step 3): [{"topic": str, "average_score": float, "answers": int}]
    topic_averages: list[dict] = Field(default_factory=list)


class ResumeUploadResponse(BaseModel):
    character_count: int
    preview: str
    # True when a resume embedding was computed + stored for matching.
    embedding_stored: bool = False


class TranscribeResponse(BaseModel):
    text: str


# --- Coding Interview Mode (ROADMAP Phase 1) --------------------------------

class CreateCodingSessionRequest(BaseModel):
    role: str = Field(min_length=1, max_length=160)
    skills: list[str] = Field(default_factory=list, max_length=20)
    language: str = Field(default="java", pattern="^(java|python|javascript|cpp)$")
    difficulty: str = Field(default="easy", pattern="^(easy|medium|hard)$")


class CodingExampleOut(BaseModel):
    input: str = ""
    output: str = ""
    explanation: str = ""


class CodingQuestionOut(BaseModel):
    id: int
    title: str
    topic: str
    description: str
    examples: list[CodingExampleOut]
    constraints: list[str]
    starter_code: dict[str, str]
    # Test inputs/expected outputs are shown so candidates can self-check;
    # hints are revealed progressively via the hint endpoint only.
    test_cases: list[dict]
    total_hints: int
    expected_time_complexity: str
    expected_space_complexity: str
    source: str


class CodingAttemptOut(BaseModel):
    id: int
    session_id: int
    kind: str
    language: str
    code: str
    custom_input: str | None = None
    results: list[dict] = Field(default_factory=list)
    passed_count: int | None = None
    total_count: int | None = None
    feedback: dict | None = None
    hints_used: int = 0
    created_at: datetime


class CodingSessionSummary(BaseModel):
    id: int
    role: str
    skills: list[str]
    language: str
    difficulty: str
    status: str
    title: str
    topic: str
    hints_revealed: int
    best_passed: int | None = None
    best_total: int | None = None
    attempt_count: int = 0
    created_at: datetime
    completed_at: datetime | None = None


class CodingSessionDetail(CodingSessionSummary):
    question: CodingQuestionOut
    revealed_hints: list[str] = Field(default_factory=list)
    attempts: list[CodingAttemptOut] = Field(default_factory=list)


class CodingHintResponse(BaseModel):
    hint: str | None
    hints_revealed: int
    total_hints: int
    has_more: bool


class RunCodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50000)
    language: str | None = Field(
        default=None, pattern="^(java|python|javascript|cpp)$"
    )
    custom_input: str = Field(default="", max_length=10000)


class SubmitCodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50000)
    language: str | None = Field(
        default=None, pattern="^(java|python|javascript|cpp)$"
    )


# --- Personalized Learning Roadmap (ROADMAP Phase 2) ------------------------

class GenerateRoadmapRequest(BaseModel):
    duration_days: int = 7

    @field_validator("duration_days")
    @classmethod
    def check_duration(cls, value: int) -> int:
        if value not in (7, 30):
            raise ValueError("duration_days must be 7 or 30")
        return value


class RoadmapTaskOut(BaseModel):
    id: int
    day_number: int
    title: str
    description: str
    topic: str
    practice: str
    completed: bool
    completed_at: datetime | None = None


class RoadmapOut(BaseModel):
    id: int
    duration_days: int
    weak_topics: list[dict]
    summary: str
    source: str
    based_on_sessions: int
    completion_percent: float
    tasks: list[RoadmapTaskOut]
    created_at: datetime
    updated_at: datetime | None = None


class UpdateRoadmapTaskRequest(BaseModel):
    completed: bool


# --- ATS Resume Analyzer (ROADMAP Phase 3) ----------------------------------

class JobDescriptionInput(BaseModel):
    title: str = Field(default="Job description", max_length=160)
    text: str = Field(min_length=1, max_length=20000)


class AnalyzeResumeRequest(BaseModel):
    resume_text: str | None = Field(default=None, max_length=50000)
    use_saved_resume: bool = False
    job_descriptions: list[JobDescriptionInput] = Field(
        default_factory=list, max_length=5
    )


class AtsAnalysisOut(BaseModel):
    id: int
    resume_source: str
    extracted: dict
    ats_score: float
    jd_results: list[dict]
    suggestions: list[str]
    improved_bullets: list[dict]
    source: str
    created_at: datetime


# --- Advanced Speech Analysis (ROADMAP Phase 4) -----------------------------

class AnalyzeSpeechRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=20000)
    duration_seconds: float | None = Field(default=None, ge=0, le=3600)
    pause_count: int | None = Field(default=None, ge=0, le=1000)
    longest_pause_seconds: float | None = Field(default=None, ge=0, le=600)
    session_id: int | None = None
    question_id: int | None = None


class SpeechAnalysisOut(BaseModel):
    id: int
    session_id: int | None = None
    question_id: int | None = None
    transcript: str
    duration_seconds: float | None = None
    metrics: dict
    suggestions: list[str]
    source: str
    created_at: datetime


# --- RAG Question Bank (ROADMAP Phase 6) ------------------------------------

class BankQuestionOut(BaseModel):
    id: int
    category: str
    topic: str
    question_text: str
    answer_outline: str
    explanation: str
    expected_keywords: list[str]
    difficulty: str
    skill_tags: list[str]
    source: str
    similarity: float | None = None


class AddBankQuestionRequest(BaseModel):
    category: str = Field(pattern="^(Technical|HR|Behavioral|Coding)$")
    topic: str = Field(min_length=1, max_length=120)
    question_text: str = Field(min_length=5, max_length=2000)
    answer_outline: str = Field(default="", max_length=5000)
    explanation: str = Field(default="", max_length=5000)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    skill_tags: list[str] = Field(default_factory=list, max_length=20)


class GroundedGenerateRequest(BaseModel):
    role: str = Field(min_length=1, max_length=160)
    skills: list[str] = Field(default_factory=list, max_length=20)
    category: str | None = Field(
        default=None, pattern="^(Technical|HR|Behavioral|Coding)$"
    )
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    count: int = Field(default=5, ge=1, le=15)


class GroundedGenerateResponse(BaseModel):
    questions: list[dict]
    retrieved: list[BankQuestionOut]
    source: str


# --- Additional Features (ROADMAP Phase 10) ---------------------------------

class BookmarkRequest(BaseModel):
    bank_question_id: int | None = None
    question_text: str = Field(min_length=1, max_length=2000)
    topic: str = Field(default="", max_length=120)
    category: str = Field(default="Technical", max_length=30)
    note: str = Field(default="", max_length=1000)


class BookmarkOut(BaseModel):
    id: int
    bank_question_id: int | None = None
    question_text: str
    topic: str
    category: str
    note: str
    created_at: datetime


class ReminderRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    message: str = Field(default="", max_length=2000)
    remind_at: datetime
    channel: str = Field(default="in_app", pattern="^(in_app|email)$")


class ReminderOut(BaseModel):
    id: int
    title: str
    message: str
    remind_at: datetime
    channel: str
    status: str
    due: bool = False
    created_at: datetime


class LanguagePreferenceRequest(BaseModel):
    preferred_language: str = Field(min_length=1, max_length=40)
