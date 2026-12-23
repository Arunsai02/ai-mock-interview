"""Interview session endpoints: create, answer, history, report, dashboard."""

from collections import Counter, defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import llm, matching
from ..config import settings
from ..database import get_db
from ..models import Answer, InterviewSession, Question, User, utcnow
from ..schemas import (
    AnswerOut,
    CreateSessionRequest,
    DashboardResponse,
    QuestionOut,
    SessionDetail,
    SessionSummary,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from ..security import get_current_user

router = APIRouter(tags=["sessions"])


# --- Serializers -----------------------------------------------------------

def _answer_out(answer: Answer) -> AnswerOut:
    return AnswerOut(
        id=answer.id,
        answer_text=answer.answer_text,
        correctness=answer.correctness,
        depth=answer.depth,
        clarity=answer.clarity,
        examples=answer.examples,
        average_score=answer.average_score,
        strengths=answer.strengths,
        gaps=answer.gaps,
        weak_topics=answer.weak_topics,
        ideal_answer_outline=answer.ideal_answer_outline,
    )


def _question_out(question: Question) -> QuestionOut:
    return QuestionOut(
        id=question.id,
        question_text=question.question_text,
        topic=question.topic,
        order_index=question.order_index,
        is_follow_up=question.is_follow_up,
        answer=_answer_out(question.answer) if question.answer else None,
    )


def _summary(session: InterviewSession) -> SessionSummary:
    answered = sum(1 for q in session.questions if q.answer is not None)
    return SessionSummary(
        id=session.id,
        role=session.role,
        topics=session.topics,
        difficulty=session.difficulty,
        status=session.status,
        overall_score=session.overall_score,
        total_questions=len(session.questions),
        answered_questions=answered,
        created_at=session.created_at,
        completed_at=session.completed_at,
        match_score=session.match_score,
        matched_skills=session.matched_skills,
        missing_skills=session.missing_skills,
    )


def _weak_topics(session: InterviewSession) -> list[str]:
    topics: list[str] = []
    for question in session.questions:
        if question.answer:
            for topic in question.answer.weak_topics:
                if topic not in topics:
                    topics.append(topic)
    return topics


def _detail(session: InterviewSession) -> SessionDetail:
    questions = [_question_out(q) for q in session.questions]
    current = next((q for q in questions if q.answer is None), None)
    return SessionDetail(
        **_summary(session).model_dump(),
        job_description=session.job_description,
        questions=questions,
        current_question=current,
        weak_topics=_weak_topics(session),
    )


def _get_owned_session(db: Session, session_id: int, user: User) -> InterviewSession:
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.user_id == user.id,
        )
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Session not found"
        )
    return session


# --- Endpoints -------------------------------------------------------------

@router.post("/sessions", response_model=SessionDetail, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Per-user daily cap (cost protection for a paid LLM key, TODO step 1).
    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    todays_sessions = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.user_id == current_user.id,
            InterviewSession.created_at >= start_of_day,
        )
        .count()
    )
    if todays_sessions >= settings.daily_session_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Daily limit reached: you can start "
                f"{settings.daily_session_limit} interviews per day. "
                "Please try again tomorrow."
            ),
        )

    topics = [t.strip() for t in payload.topics if t.strip()]

    # Resume-JD matching (TODO step 6). Everything degrades gracefully:
    # no resume and/or no JD -> match fields stay null/empty and the
    # interview works exactly as before.
    job_description = (payload.job_description or "").strip() or None
    jd_embedding = llm.embed_text(job_description) if job_description else None
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    match_score: float | None = None
    if job_description and current_user.resume_text:
        # Resumes uploaded before step 6 have text but no embedding yet;
        # compute + store it lazily on first matched session.
        if not current_user.resume_embedding:
            current_user.resume_embedding = llm.embed_text(current_user.resume_text)
        matched_skills, missing_skills = matching.compare_skills(
            current_user.resume_text, job_description
        )
        match_score = matching.match_score_percent(
            current_user.resume_embedding, jd_embedding
        )

    generated = llm.generate_questions(
        role=payload.role,
        topics=topics,
        difficulty=payload.difficulty,
        job_description=job_description,
        count=payload.num_questions,
        resume_text=current_user.resume_text,
        missing_skills=missing_skills or None,
        language=payload.language,
    )

    session = InterviewSession(
        user_id=current_user.id,
        role=payload.role.strip(),
        difficulty=payload.difficulty,
        language=payload.language,
        job_description=job_description,
        job_description_embedding=jd_embedding,
        match_score=match_score,
        status="in_progress",
    )
    session.topics = topics
    session.matched_skills = matched_skills
    session.missing_skills = missing_skills
    db.add(session)
    db.flush()

    for index, item in enumerate(generated):
        question = Question(
            session_id=session.id,
            question_text=item.question_text,
            topic=item.topic,
            order_index=index,
            is_follow_up=False,
            ideal_answer_outline=item.ideal_answer_outline,
        )
        question.expected_keywords = item.expected_keywords
        db.add(question)

    db.commit()
    db.refresh(session)
    return _detail(session)


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc())
        .all()
    )
    return [_summary(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _detail(_get_owned_session(db, session_id, current_user))


@router.post("/sessions/{session_id}/answer", response_model=SubmitAnswerResponse)
def submit_answer(
    session_id: int,
    payload: SubmitAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(db, session_id, current_user)
    if session.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This interview is already completed",
        )

    question = next(
        (q for q in session.questions if q.id == payload.question_id), None
    )
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found in this session",
        )
    if question.answer is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This question has already been answered",
        )

    result = llm.evaluate_answer(
        question_text=question.question_text,
        topic=question.topic,
        expected_keywords=question.expected_keywords,
        ideal_answer_outline=question.ideal_answer_outline,
        answer_text=payload.answer_text,
    )

    answer = Answer(
        question_id=question.id,
        answer_text=payload.answer_text.strip(),
        correctness=result.correctness,
        depth=result.depth,
        clarity=result.clarity,
        examples=result.examples,
        ideal_answer_outline=result.ideal_answer_outline,
    )
    answer.strengths = result.strengths
    answer.gaps = result.gaps
    answer.weak_topics = result.weak_topics
    db.add(answer)
    db.flush()

    # Shallow answer -> insert the follow-up as the very next question
    # (once per original question, so it cannot loop forever).
    follow_up_text = None
    if result.follow_up_question and not question.is_follow_up:
        follow_up_text = result.follow_up_question
        for other in session.questions:
            if other.order_index > question.order_index:
                other.order_index += 1
        follow_up = Question(
            session_id=session.id,
            question_text=result.follow_up_question,
            topic=question.topic,
            order_index=question.order_index + 1,
            is_follow_up=True,
            ideal_answer_outline=question.ideal_answer_outline,
        )
        follow_up.expected_keywords = question.expected_keywords
        db.add(follow_up)
        db.flush()
    db.refresh(session)

    answered = [q for q in session.questions if q.answer is not None]
    next_question = next(
        (q for q in session.questions if q.answer is None), None
    )

    if next_question is None:
        session.status = "completed"
        session.completed_at = utcnow()
        session.overall_score = round(
            sum(q.answer.average_score for q in answered) / len(answered), 2
        )

    db.commit()
    db.refresh(answer)
    db.refresh(session)

    return SubmitAnswerResponse(
        evaluation=_answer_out(answer),
        follow_up_question=follow_up_text,
        session_status=session.status,
        overall_score=session.overall_score,
        next_question=_question_out(next_question) if next_question else None,
        answered_questions=len(answered),
        total_questions=len(session.questions),
    )


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.asc(), InterviewSession.id.asc())
        .all()
    )
    completed = [s for s in sessions if s.status == "completed"]
    average = (
        round(sum(s.overall_score or 0 for s in completed) / len(completed), 2)
        if completed
        else None
    )
    recent_scores = [
        {
            "session_id": s.id,
            "role": s.role,
            "overall_score": s.overall_score,
            "created_at": s.created_at.isoformat(),
        }
        for s in completed[-10:]
    ]
    weak_counter: Counter[str] = Counter()
    for session in sessions:
        for question in session.questions:
            if question.answer:
                weak_counter.update(question.answer.weak_topics)
    weak_topics = [
        {"topic": topic, "count": count}
        for topic, count in weak_counter.most_common(5)
    ]
    # Average answer score per topic, for the dashboard bar chart (step 3).
    topic_scores: dict[str, list[float]] = defaultdict(list)
    for session in sessions:
        for question in session.questions:
            if question.answer:
                topic_scores[question.topic].append(question.answer.average_score)
    topic_averages = [
        {
            "topic": topic,
            "average_score": round(sum(scores) / len(scores), 2),
            "answers": len(scores),
        }
        for topic, scores in sorted(topic_scores.items())
    ]
    return DashboardResponse(
        total_sessions=len(sessions),
        completed_sessions=len(completed),
        average_score=average,
        recent_scores=recent_scores,
        weak_topics=weak_topics,
        topic_averages=topic_averages,
    )
