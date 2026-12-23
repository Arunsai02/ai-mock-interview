"""RAG Question Bank endpoints (ROADMAP Phase 6)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import matching, rag
from ..database import get_db
from ..models import BankQuestion, User
from ..schemas import (
    AddBankQuestionRequest,
    BankQuestionOut,
    GroundedGenerateRequest,
    GroundedGenerateResponse,
)
from ..security import get_current_user

router = APIRouter(prefix="/question-bank", tags=["question-bank"])


def _out(question: BankQuestion, similarity: float | None = None) -> BankQuestionOut:
    return BankQuestionOut(
        id=question.id, category=question.category, topic=question.topic,
        question_text=question.question_text,
        answer_outline=question.answer_outline,
        explanation=question.explanation,
        expected_keywords=question.expected_keywords,
        difficulty=question.difficulty, skill_tags=question.skill_tags,
        source=question.source, similarity=similarity,
    )


@router.get("/search", response_model=list[BankQuestionOut])
def search(
    q: str = Query(min_length=1, max_length=500),
    category: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if category and category not in ("Technical", "HR", "Behavioral", "Coding"):
        raise HTTPException(status_code=422, detail="Invalid category")
    results = rag.search_questions(db, current_user.id, q, category, limit)
    return [_out(question, similarity) for question, similarity in results]


@router.get("", response_model=list[BankQuestionOut])
def list_questions(
    category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rag.seed_question_bank(db)
    query = rag._visible(db, current_user.id)
    if category:
        query = query.filter(BankQuestion.category == category)
    questions = query.order_by(BankQuestion.category, BankQuestion.topic).limit(limit).all()
    return [_out(q) for q in questions]


@router.post("", response_model=BankQuestionOut, status_code=201)
def add_question(
    payload: AddBankQuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rag.seed_question_bank(db)
    duplicate, similarity, embedding = rag.find_duplicate(
        db, current_user.id, payload.question_text
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"A very similar question already exists (similarity "
                f"{similarity}): {duplicate.question_text}"
            ),
        )
    skill_tags = payload.skill_tags or matching.extract_skills(
        f"{payload.topic} {payload.question_text}"
    )
    question = BankQuestion(
        category=payload.category, topic=payload.topic,
        question_text=payload.question_text,
        answer_outline=payload.answer_outline,
        explanation=payload.explanation or payload.answer_outline,
        difficulty=payload.difficulty, source="user",
        created_by=current_user.id, embedding=embedding,
    )
    question.expected_keywords = []
    question.skill_tags = skill_tags
    db.add(question)
    db.commit()
    db.refresh(question)
    return _out(question)


@router.post("/generate", response_model=GroundedGenerateResponse)
def generate_grounded(
    payload: GroundedGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    questions, retrieved, source = rag.grounded_generate(
        db, current_user.id, payload.role, payload.skills,
        payload.category, payload.difficulty, payload.count,
    )
    return GroundedGenerateResponse(
        questions=questions,
        retrieved=[_out(q, sim) for q, sim in retrieved],
        source=source,
    )
