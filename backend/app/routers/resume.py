"""Resume PDF upload (TODO step 4) + resume embedding (step 6).

Extracts text with PyMuPDF and stores ONLY the text on the user record —
the raw PDF is never saved. The text is passed to generate_questions()
so the real LLM can tailor questions to the candidate's projects/skills,
and its embedding is stored for resume-JD matching (pgvector on
PostgreSQL, JSON text on SQLite; local fallback embedding in mock mode).
"""

import pymupdf as fitz  # PyMuPDF
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from .. import llm
from ..database import get_db
from ..models import User
from ..schemas import ResumeUploadResponse
from ..security import get_current_user

router = APIRouter(tags=["resume"])

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB
PREVIEW_CHARS = 300


@router.post("/resume/upload", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a PDF file",
        )
    content = await file.read()
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Resume PDF must be 5 MB or smaller",
        )
    if not content.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That file does not look like a valid PDF",
        )
    try:
        with fitz.open(stream=content, filetype="pdf") as document:
            text = "\n".join(page.get_text() for page in document).strip()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not read that PDF — try exporting it again",
        )
    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No text found in that PDF (scanned/image PDFs are not supported)",
        )

    current_user.resume_text = text
    # embed_text never raises (local fallback in mock mode / on failure),
    # so upload cannot break because an embedding provider is down.
    current_user.resume_embedding = llm.embed_text(text)
    db.commit()
    return ResumeUploadResponse(
        character_count=len(text),
        preview=text[:PREVIEW_CHARS],
        embedding_stored=bool(current_user.resume_embedding),
    )
