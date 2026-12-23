"""FastAPI entry point.

Run locally (from the backend/ folder):
    uvicorn app.main:app --reload --port 8000
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import llm, rag
from .config import settings
from .database import Base, SessionLocal, engine
from .models import User
from .routers import analytics, ats, auth, coding, extras, question_bank, resume, roadmap, sessions, speech, transcribe
from .security import hash_password


def seed_demo_user() -> None:
    """Create the demo account on first run so the app is tryable instantly."""
    db = SessionLocal()
    try:
        exists = db.query(User).filter(User.email == settings.demo_email).first()
        if exists is None:
            db.add(
                User(
                    name=settings.demo_name,
                    email=settings.demo_email,
                    password_hash=hash_password(settings.demo_password),
                )
            )
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # SQLite (local dev/tests): create tables directly for zero setup.
    # PostgreSQL: schema is managed by Alembic — run `alembic upgrade head`
    # before starting (see README), so we do not create_all there.
    if settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    seed_demo_user()
    # RAG question bank (Phase 6): seed shared questions once.
    db = SessionLocal()
    try:
        rag.seed_question_bank(db)
    except Exception:  # never block startup on seeding (e.g. pre-migration PG)
        db.rollback()
    finally:
        db.close()
    yield


app = FastAPI(title="AI Mock Interview API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(resume.router)
app.include_router(transcribe.router)
app.include_router(coding.router)
app.include_router(roadmap.router)
app.include_router(ats.router)
app.include_router(speech.router)
app.include_router(question_bank.router)
app.include_router(analytics.router)
app.include_router(extras.router)


@app.get("/health")
def health():
    return {"status": "ok", "mode": llm.llm_mode()}


@app.get("/")
def root():
    return {"message": "AI Mock Interview API. See /docs for endpoints."}
