# AI Mock Interview — MVP Plan

## Goal
A live, demoable AI mock interview app Arun can use for his own interview prep and put on his resume as the AI/ML project, alongside BookLoop and the Job Tracker.

## MVP stack
- Frontend: Next.js + TypeScript + Tailwind CSS + shadcn/ui + Recharts
- Backend: Python + FastAPI + Pydantic + SQLAlchemy + Alembic
- Database: PostgreSQL (Neon/Supabase)
- AI: LLM API with structured JSON output
- Auth: JWT (email + password)
- Deploy: Vercel (frontend), Render/Railway (backend), Neon/Supabase (DB)
- Tests: Pytest (backend), Docker + GitHub Actions

Phase 2 (only after MVP is live): Whisper voice answers, resume PDF upload (PyMuPDF), pgvector resume–JD matching.

## MVP features (build only these)
1. Register / login, plus a seeded demo account for recruiters.
2. Create interview: role (e.g. Java Developer), topics/skills, difficulty, optional job description pasted as text, number of questions (default 5).
3. Interview flow: one question at a time, text answer, optional follow-up question based on the answer.
4. Evaluation per answer: correctness, depth, clarity, examples — each /10 — plus strengths, gaps, and an ideal-answer outline.
5. Final report: overall score, topic-wise scores, weak topics, improvement suggestions.
6. History dashboard: past sessions, score trend chart, weak-topic list.
7. Demo safety: per-user session limit and a fallback set of sample questions if the LLM API fails, so the live demo never breaks.

## Cut from MVP
Voice recording/Whisper, resume upload, pgvector/RAG, payments, admin panel, mobile app, video.

## Data model
- users: id, name, email, password_hash, created_at
- interview_sessions: id, user_id, role, topics, difficulty, job_description, status, overall_score, created_at, completed_at
- questions: id, session_id, question_text, topic, order_index, is_follow_up
- answers: id, question_id, answer_text, correctness, depth, clarity, examples, feedback, ideal_answer_outline, created_at

## API endpoints
- POST /auth/register, POST /auth/login, GET /auth/me
- POST /sessions (create + generate first question)
- GET /sessions (history), GET /sessions/{id} (full report)
- POST /sessions/{id}/answer (submit answer, returns evaluation + next question or completion)
- GET /dashboard (score trend, weak topics)

## LLM evaluation output (structured JSON, validated with Pydantic)
{
  "correctness": 0-10,
  "depth": 0-10,
  "clarity": 0-10,
  "examples": 0-10,
  "strengths": ["..."],
  "gaps": ["..."],
  "ideal_answer_outline": "...",
  "follow_up_question": "... or null",
  "weak_topics": ["..."]
}

## Build order (5 days)
- Day 1: Repo setup, Next.js + FastAPI + PostgreSQL, auth, database models/migrations.
- Day 2: LLM service with structured output, session creation, question generation APIs.
- Day 3: Interview UI — setup form, question/answer flow, per-answer feedback.
- Day 4: Final report, history dashboard with charts, weak topics.
- Day 5: Polish, seed demo account + sample session, tests, deploy, README with screenshots and demo login.

## Resume bullets (use only after it is built and live)
- Built an AI mock interview platform (Next.js, FastAPI, PostgreSQL, LLM APIs) that generates role-based technical/HR questions and follow-ups from a job description.
- Implemented rubric-based answer evaluation (correctness, depth, clarity, examples) with structured LLM outputs validated via Pydantic.
- Added session history and weak-topic analytics to track interview readiness over time.

## Claude build prompt (paste this)
Build a complete AI Mock Interview Platform MVP for my resume. Stack: Next.js + TypeScript + Tailwind + shadcn/ui frontend, Python + FastAPI + SQLAlchemy backend, PostgreSQL database, JWT auth, LLM API for question generation and answer evaluation.

Features (MVP only): register/login with a seeded demo account; create an interview by role, topics, difficulty and optional pasted job description; 5 questions one at a time with text answers and optional follow-ups; per-answer evaluation scored on correctness, depth, clarity and examples (each /10) with strengths, gaps and an ideal-answer outline; final report with overall and topic-wise scores and weak topics; history dashboard with a score-trend chart. LLM responses must be structured JSON validated with Pydantic. Add a per-user session limit and fallback sample questions if the LLM API fails. Include .env.example, database migrations, Pytest tests for auth and session flow, Docker setup, and a README with setup steps and demo login. Do NOT build voice/Whisper, resume upload, payments or an admin panel yet. Build it fast and complete; I will learn the code after.
