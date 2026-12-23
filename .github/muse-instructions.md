# Muse Instructions — AI Mock Interview

## Project goal
A portfolio + personal-use AI mock interview platform. The owner (Arun, a
2024-batch CSE graduate job-hunting for software roles) uses it for his own
interview prep and as the AI/ML project on his resume, alongside BookLoop
(React/Node/MongoDB) and a Job Tracker (Angular/Spring Boot/PostgreSQL).
It must stay demoable at all times: a recruiter should be able to open the
live site, click demo login, and complete an interview in ~2 minutes.

## Current state: steps 1-8 + ROADMAP kept phases 1/2/3/4/6/9/10 DONE (2026-12-23); live deploy remains
- ROADMAP.md phases done: 1 Coding (Monaco + Judge0 only, app/coding.py),
  2 Learning Roadmap (app/learning.py), 3 ATS Analyzer (app/ats.py, PDF
  via PyMuPDF), 4 Speech Analysis (app/speech.py, audio never stored),
  6 RAG Question Bank (app/rag.py, 768-dim embeddings/pgvector, seeded),
  9 Analytics (app/analytics.py, PDF report), 10 Extras (app/extras.py:
  companies, daily challenge, bookmarks, replay, multilingual, voice
  conversation page, reminders, admin via ADMIN_EMAILS). Removed phases
  (5/7/8, STAR, personality modes, Job Tracker in-app) must NOT be added.
  Migrations now run to 0009. Frontend pages: /coding, /roadmap, /ats,
  /question-bank, /analytics, /extras, /voice, /admin, /replay/[id].
- Real LLM integration done: Gemini/OpenAI via httpx in
  `backend/app/llm.py`, env `LLM_PROVIDER`/`LLM_API_KEY`/`LLM_MODEL`,
  structured JSON validated with Pydantic, retry once, follow-up questions
  inserted after shallow answers, per-user `DAILY_SESSION_LIMIT` (429).
- Mock mode (topic bank + heuristics) is the default with no API key and
  the automatic fallback on any LLM failure. It is a feature, not a bug:
  keep it working.
- PostgreSQL + Alembic done (migrations in `backend/alembic/versions/`);
  SQLite remains default for local dev/tests via `DATABASE_URL`.
- Recharts dashboard (score trend + per-topic averages), UI polish,
  resume PDF upload (`POST /resume/upload`, text only), expanded pytest
  suite, frontend Vitest tests and GitHub Actions CI are done.
- Deployment prep done: `backend/Dockerfile` (Alembic migrations +
  uvicorn on `$PORT`), `render.yaml` Blueprint, `DEPLOYMENT.md`
  checklist (Neon → Render → Vercel). Not yet actually deployed.
- Voice answers done: `POST /transcribe` (OpenAI Whisper / Gemini inline
  audio, `TRANSCRIBE_MODEL`, 503 in mock mode, audio never stored) +
  `frontend/components/VoiceRecorder.tsx` (MediaRecorder, timer,
  playback, transcript into the answer textarea).
- Resume-JD matching done (step 6): embeddings in `llm.embed_text()`
  (OpenAI/Gemini via `EMBEDDING_MODEL`, 768 dims, deterministic local
  hashed-TF fallback in mock mode/on failure), skill dictionary +
  cosine in `backend/app/matching.py`, pgvector `vector(768)` columns
  on PostgreSQL via migration 0003 (JSON text on SQLite through
  `models.EmbeddingVector`), match % + matched/missing chips on the
  report (`frontend/components/MatchCard.tsx`) and dashboard history,
  questions biased toward missing skills.
- Remaining: the live deploy itself (needs owner's Neon/Render/Vercel
  accounts + LLM API key for real mode; mock mode deploys key-free).

## Stack
- Frontend: Next.js (App Router) + TypeScript + Tailwind CSS + Recharts
  (dashboard charts in `frontend/components/DashboardCharts.tsx`).
- Backend: Python + FastAPI + SQLAlchemy + Pydantic. JWT auth (PyJWT),
  PBKDF2 password hashing via hashlib (deliberately no bcrypt/passlib).
- Database: SQLite default locally; PostgreSQL (Neon/Supabase) via
  `DATABASE_URL` + Alembic migrations.
- Tests: pytest (backend, LLM HTTP mocked) + Vitest/React Testing
  Library (frontend, API module mocked, in `frontend/tests/`). CI in
  `.github/workflows/ci.yml` runs both plus the frontend build.

## Architecture
- `backend/app/main.py` — app entry, CORS, demo-user seeding. SQLite:
  create_all on startup; PostgreSQL: Alembic migrations only.
- `backend/app/config.py` — all settings from env vars. Never hardcode secrets.
- `backend/app/models.py` — User, InterviewSession, Question, Answer.
  List fields (topics, strengths, gaps, weak_topics, expected_keywords) are
  JSON stored in Text columns with property accessors.
- `backend/app/schemas.py` — Pydantic request/response models.
  `QuestionOut` must NEVER include grading metadata (expected_keywords,
  ideal_answer_outline) before the user answers.
- `backend/app/llm.py` — `generate_questions()`, `evaluate_answer()`,
  `transcribe_audio()` and `embed_text()` are the ONLY place AI logic
  lives. Real Gemini/OpenAI calls + mock/local fallbacks live here; keep
  signatures and the Pydantic return models (`GeneratedQuestion`,
  `EvaluationResult`) unchanged. Embeddings are always 768-dim.
- `backend/app/matching.py` — alias-aware skill dictionary,
  `extract_skills`/`compare_skills`, cosine similarity + match %.
- `backend/app/routers/auth.py` — /auth/register, /auth/login, /auth/me.
- `backend/app/routers/sessions.py` — /sessions CRUD, answer submission
  (inserts follow-up questions), daily session limit, /dashboard stats
  (incl. topic_averages). Every query must filter by the current user's id.
- `backend/app/routers/resume.py` — POST /resume/upload: PDF (max 5 MB)
  text extraction with PyMuPDF; store text only, never the raw PDF.
- `frontend/lib/api.ts` — the only place frontend API calls and shared types
  live. Pages import `api` from here; do not scatter fetch() calls in pages.
- `frontend/app/` — landing, login, register, dashboard, interview/new,
  interview/[id] (question flow + feedback + final report in one page).

## Conventions
- TypeScript strict mode; type all API responses using the interfaces in
  `frontend/lib/api.ts`. Keep those in sync with `backend/app/schemas.py`.
- Python: type hints on function signatures, Pydantic models for all
  request/response bodies, HTTPException with clear `detail` messages.
- Scores are always floats 0-10. Overall score = mean of per-answer averages.
- Env vars for every secret/config value; update `.env.example` files when
  adding one. `.env` files are gitignored — never commit real keys.
- Demo account `demo@mockinterview.test` / `Password123` is seeded on
  startup and shown in the UI on purpose. Keep it working.
- Keep changes small and runnable. After backend changes run
  `python -m pytest tests -q` from `backend/`; after frontend changes run
  `npm test` and `npm run build` from `frontend/`.

## Scope — do NOT build yet
All TODO.md feature steps are done. Do not add these unless the user
explicitly asks:
- Payments, admin panel, mobile app, video
- Redis/Celery/background queues
- Removed ROADMAP phases (5/7/8, STAR evaluator, personality modes,
  Job Tracker inside this app) — owner explicitly removed them

## Coding rules for AI features
- LLM output must be structured JSON validated with Pydantic
  (`EvaluationResult` in `backend/app/llm.py`) before use. Never trust raw
  LLM text for scores.
- If a real LLM call fails, fall back to the mock heuristic implementation
  so the demo never breaks.
- Rate-limit / cap sessions per user before exposing a paid LLM API publicly.
- API keys only via environment variables (`LLM_API_KEY`), never in code,
  never sent to the frontend. All LLM calls happen in the backend.

## Working style
- The owner builds fast first and learns the code after. Prefer complete,
  working implementations over long explanations, but keep code readable and
  commented at the "why" level so he can explain it in interviews.
- When finishing a TODO step, tick it off in TODO.md and update README.md if
  run instructions or features changed.
