# TODO — AI Mock Interview roadmap

ALL feature steps 1-8 are DONE, plus ROADMAP.md kept phases 1, 2, 3, 4,
6, 9 and 10 (coding mode, learning roadmap, ATS analyzer, speech
analysis, RAG question bank, analytics, extras) — see ROADMAP.md.
Removed phases were intentionally not built. (built with Muse, 2026-12-23): real
Gemini/OpenAI integration with mock fallback + daily limit, PostgreSQL +
Alembic, Recharts dashboard + UI polish, resume PDF upload, voice
answers, pgvector resume-JD matching, backend + frontend tests, GitHub
Actions CI, and deployment prep (Dockerfile, render.yaml, DEPLOYMENT.md
checklist). The app still runs with no API key (mock mode, SQLite,
local fallback embeddings). Remaining: actually deploying (follow
DEPLOYMENT.md with your Neon/Render/Vercel accounts) and adding your
own LLM API key for real-LLM/Whisper/embedding mode.

The original Copilot prompts are kept below for reference/learning.

---

## 1. Real LLM API integration — ✅ DONE

Replace the mock question generation/evaluation with a real LLM, keeping the
mock as fallback. Get an API key first (e.g. Google Gemini or OpenAI) and put
it in `backend/.env` as `LLM_API_KEY` — never in code.

> In `backend/app/llm.py`, integrate a real LLM API. Read the provider, API
> key and model from environment variables `LLM_PROVIDER`, `LLM_API_KEY`,
> `LLM_MODEL` (add them to `backend/.env.example`). Keep the exact same
> function signatures and Pydantic return models: `generate_questions()`
> returns `list[GeneratedQuestion]`, `evaluate_answer()` returns
> `EvaluationResult`. Prompt the LLM to return structured JSON only, parse
> it, and validate with Pydantic; retry once on invalid JSON. Use the role,
> topics, difficulty and job description to tailor questions, and include a
> follow-up question in evaluation when the answer is shallow. If the API
> key is missing or the call fails for any reason, fall back to the existing
> mock implementation so the app never breaks. Add a per-user daily session
> limit (env var, default 10) to control API cost. Update the tests to mock
> the LLM call, and update README.md. Do not change any API endpoints or
> frontend code.

## 2. PostgreSQL + Alembic migrations — ✅ DONE

Move from SQLite to PostgreSQL (free Neon or Supabase database) with proper
migrations, ready for deployment.

> Switch the backend from SQLite to PostgreSQL with Alembic migrations. Add
> `psycopg[binary]` and `alembic` to `backend/requirements.txt`. Initialise
> Alembic in `backend/`, wire `alembic/env.py` to read `DATABASE_URL` from
> the environment and use `app.models` metadata, and create the initial
> migration for the users, interview_sessions, questions and answers tables.
> Keep SQLite working for local dev and tests when `DATABASE_URL` points to
> SQLite. Remove the `create_all` call from `app/main.py` startup in favour
> of migrations, but keep demo-user seeding. Document in README.md how to
> create a free Neon database, set `DATABASE_URL` in `backend/.env`, and run
> `alembic upgrade head` on Windows PowerShell. Make sure
> `python -m pytest tests -q` still passes.

## 3. UI polish + Recharts dashboard — ✅ DONE

Make it look like a product, and add real charts.

> Polish the frontend UI and add charts. Install `recharts`. On the
> dashboard page, replace the recent-scores score bars with a Recharts line
> chart of overall score over time, and add a bar chart of average score per
> topic (extend the `/dashboard` backend response with per-topic averages if
> needed, keeping existing fields). Improve the landing page, interview
> setup form and report page styling with Tailwind: consistent spacing,
> cards, loading skeletons and empty states. Keep all existing routes and
> API contracts working, keep TypeScript strict-clean, and verify with
> `npm run build`. Do not add new features beyond presentation.

## 4. Resume PDF upload — ✅ DONE

Let users upload a resume so questions can target their actual skills.

> Add resume PDF upload. Backend: add `PyMuPDF` and `python-multipart` to
> requirements. Add a `POST /resume/upload` endpoint (authenticated) that
> accepts a PDF file (max 5 MB, validate content type), extracts text with
> PyMuPDF, stores it on the user record (add a `resume_text` column with an
> Alembic migration), and returns the extracted character count plus a short
> preview. Pass the resume text into `generate_questions()` so questions
> reference the candidate's projects and skills when available. Frontend:
> add an upload control on the new-interview page showing upload status and
> whether a resume is on file. Add tests for upload validation and text
> extraction using a small generated PDF. Never store the raw PDF file.

## 5. Whisper voice answers — ✅ DONE

Speak answers instead of typing. Do this only after step 1 (real LLM) works.

> Add voice answers using Whisper transcription. Frontend: on the interview
> page, add a record button using the browser MediaRecorder API with
> start/stop, a recording timer, and playback; on stop, upload the audio to
> the backend and put the returned transcript into the answer textarea so the
> user can edit before submitting. Backend: add a
> `POST /transcribe` endpoint (authenticated, max 10 MB audio) that sends the
> audio to the Whisper API using `LLM_API_KEY` from the environment and
> returns `{"text": ...}`; handle API errors with a clear message and keep
> typing fully working as the fallback. Do not store audio files. Update
> README.md and `.env.example` files.

## 6. pgvector resume–JD matching — ✅ DONE

The "real ML" layer: embeddings for resume/job-description matching and a
skill-gap view. Requires step 2 (PostgreSQL) and step 4 (resume upload).

> Add embeddings-based resume–job-description matching with pgvector.
> Backend: enable the pgvector extension via an Alembic migration, add an
> embedding column for the user's resume and for each session's job
> description, and generate embeddings through the LLM provider's embedding
> API (key from environment). On session creation, compute cosine similarity
> between resume and job description, extract matched and missing skills,
> store them on the session, and bias generated questions toward the missing
> skills. Expose match score and skill gaps in the session detail response.
> Frontend: show the match score and missing-skills chips on the interview
> report page. Keep everything working when no resume or job description is
> provided, and keep mock mode functional without an API key.

## 7. Tests expansion — ✅ DONE (backend pytest + frontend Vitest + CI)

Raise confidence before deployment and for interview talking points.

> Expand test coverage. Backend: add pytest tests for session ownership
> isolation on answer submission, invalid difficulty/question-count
> validation, dashboard stats with multiple sessions, weak-topic
> aggregation, and the mock LLM evaluation scoring (strong vs weak answers).
> Frontend: set up Vitest + React Testing Library, and add tests for the
> ScoreBar component, the login form (success + error), and the
> new-interview form topic handling, mocking the API module. Add a GitHub
> Actions workflow `.github/workflows/ci.yml` that runs backend pytest and
> frontend build + tests on push. Update README.md with how to run all tests
> on Windows.

## 8. Deployment (Vercel + Render + Neon) — ✅ PREP DONE (follow DEPLOYMENT.md to go live)

Put it live with a demo link for the resume. Requires steps 1 and 2.

> Prepare this project for deployment: frontend on Vercel, backend on
> Render, PostgreSQL on Neon. Add a `backend/Dockerfile` (or Render start
> command) that runs Alembic migrations then
> `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Make CORS origins and
> `NEXT_PUBLIC_API_URL` fully environment-driven and document every required
> env var for each platform in README.md as a checklist: Render
> (`DATABASE_URL`, `JWT_SECRET`, `LLM_API_KEY`, `LLM_MODEL`, `CORS_ORIGINS`),
> Vercel (`NEXT_PUBLIC_API_URL`), Neon (connection string format). Add a
> `render.yaml` if useful. Verify the demo login still seeds on a fresh
> database, the health endpoint responds, and update README.md with the
> deployment steps and a placeholder for the live demo URL and demo login.
> Do not commit any real secrets.

---

## Done

- [x] Base version: Next.js + FastAPI + SQLite + mock LLM, auth + demo
  login, interview flow, scored feedback, final report, history/dashboard,
  backend tests, README, Copilot instructions.
- [x] Step 1: Gemini + OpenAI via httpx, structured JSON + Pydantic
  validation, retry once, mock fallback, follow-up questions,
  DAILY_SESSION_LIMIT (429), LLM tests with mocked HTTP.
- [x] Step 2: psycopg + Alembic (initial migration, env reads
  DATABASE_URL), SQLite still works locally/in tests, Neon docs in README.
- [x] Step 3: Recharts line + bar charts on dashboard (topic_averages
  added to /dashboard), landing/setup/report polish, skeletons, empty
  states.
- [x] Step 4: resume PDF upload (PyMuPDF, 5 MB, text only stored,
  resume_text migration 0002), resume passed into question generation,
  upload UI on new-interview page.
- [x] Step 5: voice answers — POST /transcribe (auth, 10 MB, webm/mp4/
  m4a/wav/mp3/ogg; OpenAI Whisper or Gemini inline audio via
  TRANSCRIBE_MODEL, clear 503 in mock mode, audio never stored),
  VoiceRecorder component (MediaRecorder, timer, playback, transcript
  into the answer box, mic-denied/unsupported handling), backend +
  frontend tests with mocked provider/browser APIs.
- [x] Step 7: backend tests expanded (21 total), frontend Vitest + React
  Testing Library tests (18: ScoreBar, login, new-interview topics, Nav),
  .github/workflows/ci.yml runs backend pytest + Alembic check + frontend
  tests + build.
- [x] Step 6: pgvector resume-JD matching — migration 0003 (CREATE
  EXTENSION vector + vector(768) columns on PostgreSQL, JSON text on
  SQLite), OpenAI/Gemini embeddings via EMBEDDING_MODEL with
  deterministic local hashed-TF fallback in mock mode, alias-aware
  skill dictionary (matched/missing chips), match % on report +
  dashboard history, questions biased toward missing skills, backend +
  frontend tests with mocked provider calls.
- [x] Step 8 prep: backend/Dockerfile (migrations + uvicorn on $PORT) +
  .dockerignore, render.yaml Blueprint (secrets via sync:false /
  generateValue), env-driven CORS_ORIGINS, DEPLOYMENT.md Neon → Render →
  Vercel checklist. Actual deploy still needs Arun's accounts + LLM key.
