"""Coding Interview Mode endpoints (ROADMAP Phase 1).

Every query filters by the current user's id. Code execution goes only
through Judge0 (app.coding.execute_code); unavailable Judge0 -> 503 with
a clear message, no attempt saved, no fake results.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import coding
from ..config import settings
from ..database import get_db
from ..models import CodingAttempt, CodingQuestion, CodingSession, User, utcnow
from ..schemas import (
    CodingAttemptOut,
    CodingHintResponse,
    CodingQuestionOut,
    CodingSessionDetail,
    CodingSessionSummary,
    CreateCodingSessionRequest,
    RunCodeRequest,
    SubmitCodeRequest,
)
from ..security import get_current_user

router = APIRouter(prefix="/coding", tags=["coding"])


def _attempt_out(attempt: CodingAttempt) -> CodingAttemptOut:
    return CodingAttemptOut(
        id=attempt.id, session_id=attempt.session_id, kind=attempt.kind,
        language=attempt.language, code=attempt.code,
        custom_input=attempt.custom_input, results=attempt.results,
        passed_count=attempt.passed_count, total_count=attempt.total_count,
        feedback=attempt.feedback, hints_used=attempt.hints_used,
        created_at=attempt.created_at,
    )


def _summary(session: CodingSession) -> CodingSessionSummary:
    return CodingSessionSummary(
        id=session.id, role=session.role, skills=session.skills,
        language=session.language, difficulty=session.difficulty,
        status=session.status,
        title=session.question.title if session.question else "",
        topic=session.question.topic if session.question else "",
        hints_revealed=session.hints_revealed,
        best_passed=session.best_passed, best_total=session.best_total,
        attempt_count=len(session.attempts),
        created_at=session.created_at, completed_at=session.completed_at,
    )


def _detail(session: CodingSession) -> CodingSessionDetail:
    question = session.question
    return CodingSessionDetail(
        **_summary(session).model_dump(),
        question=CodingQuestionOut(
            id=question.id, title=question.title, topic=question.topic,
            description=question.description, examples=question.examples,
            constraints=question.constraints,
            starter_code=question.starter_code,
            test_cases=question.test_cases,
            total_hints=len(question.hints),
            expected_time_complexity=question.expected_time_complexity,
            expected_space_complexity=question.expected_space_complexity,
            source=question.source,
        ),
        revealed_hints=question.hints[: session.hints_revealed],
        attempts=[_attempt_out(a) for a in session.attempts],
    )


def _get_owned(db: Session, session_id: int, user: User) -> CodingSession:
    session = (
        db.query(CodingSession)
        .filter(CodingSession.id == session_id, CodingSession.user_id == user.id)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Coding session not found")
    return session


@router.post("/sessions", response_model=CodingSessionDetail, status_code=201)
def create_coding_session(
    payload: CreateCodingSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    todays = (
        db.query(CodingSession)
        .filter(
            CodingSession.user_id == current_user.id,
            CodingSession.created_at >= start_of_day,
        )
        .count()
    )
    if todays >= settings.coding_daily_session_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Daily limit reached: you can start "
                f"{settings.coding_daily_session_limit} coding sessions per day."
            ),
        )
    skills = [s.strip()[:80] for s in payload.skills if s.strip()]
    generated, source = coding.generate_coding_question(
        payload.role.strip(), skills, payload.language, payload.difficulty
    )
    session = CodingSession(
        user_id=current_user.id, role=payload.role.strip(),
        language=payload.language, difficulty=payload.difficulty,
    )
    session.skills = skills
    db.add(session)
    db.flush()
    question = CodingQuestion(
        session_id=session.id, title=generated.title, topic=generated.topic,
        description=generated.description,
        expected_time_complexity=generated.expected_time_complexity,
        expected_space_complexity=generated.expected_space_complexity,
        source=source,
    )
    question.examples = [e.model_dump() for e in generated.examples]
    question.constraints = generated.constraints
    question.starter_code = generated.starter_code
    question.test_cases = [t.model_dump() for t in generated.test_cases]
    question.hints = generated.hints
    db.add(question)
    db.commit()
    db.refresh(session)
    return _detail(session)


@router.get("/sessions", response_model=list[CodingSessionSummary])
def list_coding_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = (
        db.query(CodingSession)
        .filter(CodingSession.user_id == current_user.id)
        .order_by(CodingSession.created_at.desc(), CodingSession.id.desc())
        .all()
    )
    return [_summary(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=CodingSessionDetail)
def get_coding_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _detail(_get_owned(db, session_id, current_user))


@router.post("/sessions/{session_id}/hint", response_model=CodingHintResponse)
def reveal_hint(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned(db, session_id, current_user)
    hints = session.question.hints
    if session.hints_revealed >= len(hints):
        return CodingHintResponse(
            hint=None, hints_revealed=session.hints_revealed,
            total_hints=len(hints), has_more=False,
        )
    hint = hints[session.hints_revealed]
    session.hints_revealed += 1
    db.commit()
    return CodingHintResponse(
        hint=hint, hints_revealed=session.hints_revealed,
        total_hints=len(hints),
        has_more=session.hints_revealed < len(hints),
    )


def _execute_or_503(language: str, code: str, stdin: str) -> dict:
    try:
        return coding.execute_code(language, code, stdin)
    except coding.Judge0Unavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/sessions/{session_id}/run", response_model=CodingAttemptOut)
def run_code(
    session_id: int,
    payload: RunCodeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned(db, session_id, current_user)
    language = payload.language or session.language
    result = _execute_or_503(language, payload.code, payload.custom_input)
    attempt = CodingAttempt(
        session_id=session.id, kind="run", language=language,
        code=payload.code, custom_input=payload.custom_input,
        hints_used=session.hints_revealed,
    )
    attempt.results = [{
        "stdin": payload.custom_input, "expected_stdout": None,
        "passed": None, **result,
    }]
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return _attempt_out(attempt)


@router.post("/sessions/{session_id}/submit", response_model=CodingAttemptOut)
def submit_code(
    session_id: int,
    payload: SubmitCodeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned(db, session_id, current_user)
    language = payload.language or session.language
    results = []
    for test_case in session.question.test_cases:
        stdin = test_case.get("stdin", "")
        expected = test_case.get("expected_stdout", "")
        result = _execute_or_503(language, payload.code, stdin)
        results.append({
            "stdin": stdin, "expected_stdout": expected,
            "passed": coding.outputs_match(result["stdout"], expected)
            and not result["compile_output"],
            **result,
        })
    passed = sum(1 for r in results if r["passed"])
    feedback = coding.generate_feedback(
        session.question, language, payload.code, results,
        session.hints_revealed,
    )
    attempt = CodingAttempt(
        session_id=session.id, kind="submit", language=language,
        code=payload.code, passed_count=passed, total_count=len(results),
        hints_used=session.hints_revealed,
    )
    attempt.results = results
    attempt.feedback = feedback.model_dump()
    db.add(attempt)
    if session.best_passed is None or passed > session.best_passed:
        session.best_passed = passed
        session.best_total = len(results)
    if results and passed == len(results):
        session.status = "completed"
        session.completed_at = utcnow()
    db.commit()
    db.refresh(attempt)
    return _attempt_out(attempt)


@router.get("/attempts", response_model=list[CodingAttemptOut])
def list_attempts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    attempts = (
        db.query(CodingAttempt)
        .join(CodingSession, CodingAttempt.session_id == CodingSession.id)
        .filter(CodingSession.user_id == current_user.id)
        .order_by(CodingAttempt.created_at.desc(), CodingAttempt.id.desc())
        .limit(100)
        .all()
    )
    return [_attempt_out(a) for a in attempts]


@router.get("/attempts/{attempt_id}", response_model=CodingAttemptOut)
def get_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    attempt = (
        db.query(CodingAttempt)
        .join(CodingSession, CodingAttempt.session_id == CodingSession.id)
        .filter(
            CodingAttempt.id == attempt_id,
            CodingSession.user_id == current_user.id,
        )
        .first()
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Attempt not found")
    return _attempt_out(attempt)
