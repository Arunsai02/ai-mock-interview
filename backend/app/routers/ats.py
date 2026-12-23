"""ATS Resume Analyzer endpoints (ROADMAP Phase 3)."""

import json

import pymupdf as fitz
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from .. import ats
from ..database import get_db
from ..models import AtsAnalysis, User
from ..schemas import AnalyzeResumeRequest, AtsAnalysisOut
from ..security import get_current_user

router = APIRouter(prefix="/ats", tags=["ats"])

MAX_RESUME_BYTES = 5 * 1024 * 1024


def _out(analysis: AtsAnalysis) -> AtsAnalysisOut:
    return AtsAnalysisOut(
        id=analysis.id, resume_source=analysis.resume_source,
        extracted=analysis.extracted, ats_score=analysis.ats_score,
        jd_results=analysis.jd_results, suggestions=analysis.suggestions,
        improved_bullets=analysis.improved_bullets, source=analysis.source,
        created_at=analysis.created_at,
    )


def _save(db, user, resume_text, source, job_descriptions) -> AtsAnalysis:
    result = ats.analyze_resume(resume_text, job_descriptions)
    analysis = AtsAnalysis(
        user_id=user.id, resume_source=source,
        ats_score=result["ats_score"], source=result["source"],
    )
    analysis.extracted = result["extracted"]
    analysis.jd_results = result["jd_results"]
    analysis.suggestions = result["suggestions"]
    analysis.improved_bullets = result["improved_bullets"]
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


@router.post("/analyze", response_model=AtsAnalysisOut, status_code=201)
def analyze(
    payload: AnalyzeResumeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.use_saved_resume:
        if not current_user.resume_text:
            raise HTTPException(
                status_code=400,
                detail="No saved resume on file — upload one or paste resume text.",
            )
        resume_text, source = current_user.resume_text, "saved"
    elif payload.resume_text and payload.resume_text.strip():
        resume_text, source = payload.resume_text.strip(), "pasted"
    else:
        raise HTTPException(
            status_code=400,
            detail="Paste resume text, upload a PDF, or use your saved resume.",
        )
    jds = [jd.model_dump() for jd in payload.job_descriptions]
    return _out(_save(db, current_user, resume_text, source, jds))


@router.post("/analyze-upload", response_model=AtsAnalysisOut, status_code=201)
async def analyze_upload(
    file: UploadFile = File(...),
    job_descriptions: str = Form(default="[]"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Please upload a PDF file")
    content = await file.read()
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="Resume PDF must be 5 MB or smaller")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="That file does not look like a valid PDF")
    try:
        with fitz.open(stream=content, filetype="pdf") as document:
            text = "\n".join(page.get_text() for page in document).strip()
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read that PDF")
    if not text:
        raise HTTPException(status_code=400, detail="No text found in that PDF")
    try:
        jds = json.loads(job_descriptions)
        assert isinstance(jds, list)
        jds = [
            {"title": str(jd.get("title", "Job description"))[:160],
             "text": str(jd.get("text", ""))[:20000]}
            for jd in jds[:5] if isinstance(jd, dict) and jd.get("text")
        ]
    except (ValueError, AssertionError):
        raise HTTPException(status_code=422, detail="job_descriptions must be a JSON list")
    # Also save as the user's resume (text only) so other features reuse it.
    from .. import llm

    current_user.resume_text = text
    current_user.resume_embedding = llm.embed_text(text)
    db.commit()
    return _out(_save(db, current_user, text, "upload", jds))


@router.get("", response_model=list[AtsAnalysisOut])
def list_analyses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    analyses = (
        db.query(AtsAnalysis)
        .filter(AtsAnalysis.user_id == current_user.id)
        .order_by(AtsAnalysis.created_at.desc(), AtsAnalysis.id.desc())
        .limit(20)
        .all()
    )
    return [_out(a) for a in analyses]


def _get_owned(db, analysis_id, user) -> AtsAnalysis:
    analysis = (
        db.query(AtsAnalysis)
        .filter(AtsAnalysis.id == analysis_id, AtsAnalysis.user_id == user.id)
        .first()
    )
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@router.get("/{analysis_id}", response_model=AtsAnalysisOut)
def get_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _out(_get_owned(db, analysis_id, current_user))


@router.get("/{analysis_id}/report.pdf")
def download_report(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    analysis = _get_owned(db, analysis_id, current_user)
    return Response(
        content=ats.build_pdf_report(analysis),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="ats-report-{analysis.id}.pdf"'
        },
    )
