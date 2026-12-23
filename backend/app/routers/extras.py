"""Additional Features endpoints (ROADMAP Phase 10).

Company prep, daily challenges, bookmarks, session replay, multilingual
preference, reminders (in-app; email only when SMTP is configured —
never fake delivery) and the admin dashboard.
"""

import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import extras, rag
from ..config import settings
from ..database import get_db
from ..models import (
    AtsAnalysis,
    BankQuestion,
    Bookmark,
    CodingAttempt,
    CodingSession,
    DailyChallengeCompletion,
    InterviewSession,
    Reminder,
    SpeechAnalysis,
    User,
)
from ..routers.question_bank import _out as bank_out
from ..schemas import (
    BookmarkOut,
    BookmarkRequest,
    LanguagePreferenceRequest,
    ReminderOut,
    ReminderRequest,
    UserOut,
)
from ..security import get_current_user

router = APIRouter(prefix="/extras", tags=["extras"])


def _is_admin(user: User) -> bool:
    return bool(user.is_admin) or user.email.lower() in settings.admin_emails


# --- Company-specific preparation -------------------------------------------

@router.get("/companies")
def list_companies(current_user: User = Depends(get_current_user)):
    return extras.COMPANIES


@router.get("/companies/{slug}")
def company_detail(
    slug: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company = extras.company_by_slug(slug)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    query = f"{company['name']} {' '.join(company['focus'])} interview"
    retrieved = rag.search_questions(db, current_user.id, query, None, limit=10)
    return {
        **company,
        "questions": [bank_out(q, sim).model_dump() for q, sim in retrieved],
    }


# --- Daily challenges --------------------------------------------------------

@router.get("/daily-challenge")
def get_daily_challenge(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    challenge = extras.daily_challenge()
    completed = (
        db.query(DailyChallengeCompletion)
        .filter(
            DailyChallengeCompletion.user_id == current_user.id,
            DailyChallengeCompletion.challenge_date == challenge["date"],
        )
        .first()
    )
    streak = (
        db.query(DailyChallengeCompletion)
        .filter(DailyChallengeCompletion.user_id == current_user.id)
        .count()
    )
    return {**challenge, "completed": completed is not None,
            "total_completed": streak}


@router.post("/daily-challenge/complete")
def complete_daily_challenge(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    challenge = extras.daily_challenge()
    existing = (
        db.query(DailyChallengeCompletion)
        .filter(
            DailyChallengeCompletion.user_id == current_user.id,
            DailyChallengeCompletion.challenge_date == challenge["date"],
        )
        .first()
    )
    if existing is None:
        db.add(DailyChallengeCompletion(
            user_id=current_user.id, challenge_date=challenge["date"],
            challenge_key=challenge["key"],
        ))
        db.commit()
    return get_daily_challenge(db, current_user)


# --- Bookmarks ---------------------------------------------------------------

def _bookmark_out(bookmark: Bookmark) -> BookmarkOut:
    return BookmarkOut(
        id=bookmark.id, bank_question_id=bookmark.bank_question_id,
        question_text=bookmark.question_text, topic=bookmark.topic,
        category=bookmark.category, note=bookmark.note,
        created_at=bookmark.created_at,
    )


@router.get("/bookmarks", response_model=list[BookmarkOut])
def list_bookmarks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    bookmarks = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id)
        .order_by(Bookmark.created_at.desc(), Bookmark.id.desc())
        .all()
    )
    return [_bookmark_out(b) for b in bookmarks]


@router.post("/bookmarks", response_model=BookmarkOut, status_code=201)
def add_bookmark(
    payload: BookmarkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.bank_question_id is not None:
        existing = (
            db.query(Bookmark)
            .filter(
                Bookmark.user_id == current_user.id,
                Bookmark.bank_question_id == payload.bank_question_id,
            )
            .first()
        )
        if existing:
            return _bookmark_out(existing)
    bookmark = Bookmark(user_id=current_user.id, **payload.model_dump())
    db.add(bookmark)
    db.commit()
    db.refresh(bookmark)
    return _bookmark_out(bookmark)


@router.delete("/bookmarks/{bookmark_id}")
def delete_bookmark(
    bookmark_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    bookmark = (
        db.query(Bookmark)
        .filter(Bookmark.id == bookmark_id, Bookmark.user_id == current_user.id)
        .first()
    )
    if bookmark is None:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    db.delete(bookmark)
    db.commit()
    return {"deleted": True}


# --- Session replay ----------------------------------------------------------

@router.get("/sessions/{session_id}/replay")
def session_replay(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(InterviewSession)
        .filter(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
        .first()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    speech_rows = (
        db.query(SpeechAnalysis)
        .filter(
            SpeechAnalysis.user_id == current_user.id,
            SpeechAnalysis.session_id == session.id,
        )
        .all()
    )
    speech_by_question = {row.question_id: row for row in speech_rows}
    transcript = []
    for question in session.questions:
        speech = speech_by_question.get(question.id)
        transcript.append({
            "order_index": question.order_index,
            "topic": question.topic,
            "question_text": question.question_text,
            "is_follow_up": question.is_follow_up,
            "answer_text": question.answer.answer_text if question.answer else None,
            "average_score": (
                question.answer.average_score if question.answer else None
            ),
            "strengths": question.answer.strengths if question.answer else [],
            "gaps": question.answer.gaps if question.answer else [],
            "speech": (
                {"metrics": speech.metrics, "suggestions": speech.suggestions}
                if speech else None
            ),
        })
    return {
        "session_id": session.id, "role": session.role,
        "topics": session.topics, "difficulty": session.difficulty,
        "language": session.language, "status": session.status,
        "overall_score": session.overall_score,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "transcript": transcript,
    }


# --- Multilingual preference -------------------------------------------------

SUPPORTED_LANGUAGES = [
    "English", "Hindi", "Telugu", "Tamil", "Kannada", "Malayalam",
    "Marathi", "Bengali", "Spanish", "French", "German",
]


@router.get("/languages")
def list_languages(current_user: User = Depends(get_current_user)):
    return {
        "languages": SUPPORTED_LANGUAGES,
        "preferred_language": current_user.preferred_language or "English",
        "note": (
            "Real-LLM mode generates questions/feedback in the chosen "
            "language; mock mode question bank is English."
        ),
    }


@router.patch("/language", response_model=UserOut)
def set_language(
    payload: LanguagePreferenceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(current_user)
    from .auth import _user_out

    return _user_out(current_user)


# --- Reminders ---------------------------------------------------------------

def _reminder_out(reminder: Reminder) -> ReminderOut:
    remind_at = reminder.remind_at
    if remind_at.tzinfo is None:
        remind_at = remind_at.replace(tzinfo=timezone.utc)
    return ReminderOut(
        id=reminder.id, title=reminder.title, message=reminder.message,
        remind_at=reminder.remind_at, channel=reminder.channel,
        status=reminder.status,
        due=reminder.status == "pending" and remind_at <= datetime.now(timezone.utc),
        created_at=reminder.created_at,
    )


@router.get("/reminders", response_model=list[ReminderOut])
def list_reminders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reminders = (
        db.query(Reminder)
        .filter(Reminder.user_id == current_user.id)
        .order_by(Reminder.remind_at.asc())
        .all()
    )
    return [_reminder_out(r) for r in reminders]


@router.post("/reminders", response_model=ReminderOut, status_code=201)
def create_reminder(
    payload: ReminderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reminder = Reminder(user_id=current_user.id, **payload.model_dump())
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return _reminder_out(reminder)


@router.patch("/reminders/{reminder_id}/done", response_model=ReminderOut)
def complete_reminder(
    reminder_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reminder = (
        db.query(Reminder)
        .filter(Reminder.id == reminder_id, Reminder.user_id == current_user.id)
        .first()
    )
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    reminder.status = "done"
    db.commit()
    db.refresh(reminder)
    return _reminder_out(reminder)


@router.delete("/reminders/{reminder_id}")
def delete_reminder(
    reminder_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reminder = (
        db.query(Reminder)
        .filter(Reminder.id == reminder_id, Reminder.user_id == current_user.id)
        .first()
    )
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    db.delete(reminder)
    db.commit()
    return {"deleted": True}


@router.post("/reminders/{reminder_id}/send-email")
def send_reminder_email(
    reminder_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reminder = (
        db.query(Reminder)
        .filter(Reminder.id == reminder_id, Reminder.user_id == current_user.id)
        .first()
    )
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    if not (settings.smtp_host and settings.smtp_from):
        raise HTTPException(
            status_code=503,
            detail=(
                "Email reminders are not configured: set SMTP_HOST, "
                "SMTP_USERNAME, SMTP_PASSWORD and SMTP_FROM in backend/.env. "
                "The reminder still works in-app."
            ),
        )
    message = EmailMessage()
    message["Subject"] = f"Reminder: {reminder.title}"
    message["From"] = settings.smtp_from
    message["To"] = current_user.email
    message.set_content(reminder.message or reminder.title)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="Email send failed; check SMTP settings."
        ) from exc
    reminder.status = "sent"
    db.commit()
    return {"sent": True, "to": current_user.email}


# --- Admin dashboard ---------------------------------------------------------

def _require_admin(user: User) -> None:
    if not _is_admin(user):
        raise HTTPException(
            status_code=403,
            detail="Admin access required (set ADMIN_EMAILS in backend/.env).",
        )


@router.get("/admin/stats")
def admin_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    return {
        "users": db.query(User).count(),
        "interview_sessions": db.query(InterviewSession).count(),
        "coding_sessions": db.query(CodingSession).count(),
        "coding_attempts": db.query(CodingAttempt).count(),
        "bank_questions": db.query(BankQuestion).count(),
        "speech_analyses": db.query(SpeechAnalysis).count(),
        "ats_analyses": db.query(AtsAnalysis).count(),
        "bookmarks": db.query(Bookmark).count(),
        "reminders": db.query(Reminder).count(),
        "recent_users": [
            {"id": u.id, "name": u.name, "email": u.email,
             "is_admin": _is_admin(u)}
            for u in db.query(User).order_by(User.id.desc()).limit(20).all()
        ],
    }


@router.delete("/admin/bank-questions/{question_id}")
def admin_delete_bank_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    question = db.query(BankQuestion).filter(BankQuestion.id == question_id).first()
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    db.delete(question)
    db.commit()
    return {"deleted": True}
