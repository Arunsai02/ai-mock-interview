"""Advanced Speech Analysis endpoints (ROADMAP Phase 4). Audio never stored."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import speech
from ..database import get_db
from ..models import InterviewSession, SpeechAnalysis, User
from ..schemas import AnalyzeSpeechRequest, SpeechAnalysisOut
from ..security import get_current_user

router = APIRouter(prefix="/speech", tags=["speech"])


def _out(analysis: SpeechAnalysis) -> SpeechAnalysisOut:
    return SpeechAnalysisOut(
        id=analysis.id, session_id=analysis.session_id,
        question_id=analysis.question_id, transcript=analysis.transcript,
        duration_seconds=analysis.duration_seconds, metrics=analysis.metrics,
        suggestions=analysis.suggestions, source=analysis.source,
        created_at=analysis.created_at,
    )


@router.post("/analyze", response_model=SpeechAnalysisOut, status_code=201)
def analyze_speech(
    payload: AnalyzeSpeechRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Optional session link must belong to the user.
    if payload.session_id is not None:
        owned = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.id == payload.session_id,
                InterviewSession.user_id == current_user.id,
            )
            .first()
        )
        if owned is None:
            raise HTTPException(status_code=404, detail="Session not found")
    result = speech.analyze_speech(
        payload.transcript, payload.duration_seconds,
        payload.pause_count, payload.longest_pause_seconds,
    )
    analysis = SpeechAnalysis(
        user_id=current_user.id, session_id=payload.session_id,
        question_id=payload.question_id,
        transcript=payload.transcript.strip(),
        duration_seconds=payload.duration_seconds, source=result["source"],
    )
    analysis.metrics = result["metrics"]
    analysis.suggestions = result["suggestions"]
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return _out(analysis)


@router.get("", response_model=list[SpeechAnalysisOut])
def list_analyses(
    session_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(SpeechAnalysis).filter(
        SpeechAnalysis.user_id == current_user.id
    )
    if session_id is not None:
        query = query.filter(SpeechAnalysis.session_id == session_id)
    analyses = (
        query.order_by(SpeechAnalysis.created_at.desc(), SpeechAnalysis.id.desc())
        .limit(50)
        .all()
    )
    return [_out(a) for a in analyses]
