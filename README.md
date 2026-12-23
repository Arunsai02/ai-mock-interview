# AI Mock Interview

**Live demo:** https://ai-mock-interview-seven-ochre.vercel.app — click "Try the demo" (backend on Render free tier may take ~50s to wake on first load).

Practice role-based mock interviews with scored feedback. Pick a role and
topics, answer questions one at a time, get a follow-up when your answer is
shallow, and finish with a report showing weak topics to revise. A dashboard
charts your score trend and per-topic averages over time.

> **Runs immediately with no API key and no database setup** (SQLite + mock
> LLM mode: built-in question bank + heuristic scoring). Add a Gemini or
> OpenAI key in `backend/.env` to switch to a real LLM — questions then get
> tailored to the job description and your uploaded resume, with automatic
> fallback to mock mode if the LLM call ever fails.

## Features

- Auth (JWT) + one-click demo login
- Create interview: role, topics, difficulty, optional pasted job
  description, question count
- Optional resume PDF upload (text extracted with PyMuPDF, raw PDF never
  stored) so questions can reference your projects and skills
- Resume-JD matching: upload a resume + paste a job description and the
  report shows a match % (embedding cosine similarity, pgvector on
  PostgreSQL) with matched/missing skill chips; questions are biased
  toward the missing skills. Works in mock mode too (local fallback
  embedding + alias-aware skill dictionary, no API key needed)
- One question at a time, per-answer feedback: correctness / depth /
  clarity / examples (each /10), strengths, gaps, ideal-answer outline
- Follow-up question inserted automatically after a shallow answer
  (real-LLM mode)
- Voice answers: record in the browser, transcript lands in the answer
  box for editing before submit (OpenAI Whisper / Gemini; needs an API
  key — in mock mode you get a clear message and typing still works)
- Final report with overall score, per-question breakdown, weak topics
- Dashboard: Recharts score-over-time line chart, average-score-by-topic
  bar chart, weak-topic aggregation, full history
- Per-user daily session limit (`DAILY_SESSION_LIMIT`, default 10) to
  protect a paid LLM key
- **Coding Interview Mode** (`/coding`): Java/Python/JavaScript/C++,
  Easy/Medium/Hard stdin/stdout problems (mock bank or LLM-generated),
  Monaco editor, Judge0 execution (run with custom input, submit against
  test cases, per-test pass/fail + time/memory), progressive hints,
  code feedback, attempt history
- **Personalized Learning Roadmap** (`/roadmap`): weak-topic analysis →
  7-day / 30-day daily-task plans with completion tracking
- **ATS Resume Analyzer** (`/ats`): section/skill extraction, weak-verb
  and vague-bullet detection, JD keyword match across multiple JDs,
  improved bullets, downloadable PDF report
- **Speech analysis**: filler words, WPM pace, pauses (browser silence
  detection), repeated words/phrases, clarity score — shown beside the
  answer evaluation; audio never stored
- **RAG Question Bank** (`/question-bank`): seeded Technical/HR/
  Behavioral/Coding bank with 768-dim embeddings (pgvector), semantic
  search, duplicate rejection, grounded question generation
- **Analytics** (`/analytics`): latest vs previous, improvement trend,
  skill-wise performance, repeated weak topics, 30/90-day views,
  coding + communication summaries, downloadable PDF report
- **Extras** (`/extras`, `/voice`, `/admin`): company prep collections
  (Infosys/TCS/Amazon/Google/Microsoft/Flipkart/startups), daily
  challenges, bookmarks, session replay, multilingual interviews,
  conversational voice interview (TTS + recording + spoken feedback),
  reminders (in-app; email via optional SMTP), admin dashboard
  (`ADMIN_EMAILS`)
- PostgreSQL-ready with Alembic migrations; SQLite for local dev/tests
- Backend pytest suite (LLM calls mocked in tests) + frontend Vitest /
  React Testing Library tests + GitHub Actions CI
- Deployment-ready: backend `Dockerfile` + `render.yaml` (Render),
  Vercel frontend, Neon PostgreSQL — see [DEPLOYMENT.md](DEPLOYMENT.md)

## Demo login

```
Email:    demo@mockinterview.test
Password: Password123
```

Or click **"Try the demo"** on the home page.

## Run it (Windows, PowerShell)

You need Python 3.11+ and Node.js 20+ installed. Open the project folder in
VS Code, then use two terminals.

**Terminal 1 — backend (FastAPI on http://localhost:8000):**

```powershell
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

If PowerShell blocks the activate script, run once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.

**Terminal 2 — frontend (Next.js on http://localhost:3000):**

```powershell
cd frontend
npm install
npm run dev
```

Then open http://localhost:3000 and click **Try the demo**.
API docs (Swagger) are at http://localhost:8000/docs, and
http://localhost:8000/health reports the active LLM mode (`mock`,
`gemini` or `openai`).

No `.env` file is needed for local runs — defaults just work (SQLite file
`backend/mock_interview.db` is created automatically, demo user seeded).
See `backend/.env.example` and `frontend/.env.example` for options.

## Enable the real LLM (Gemini or OpenAI)

1. Get an API key (Google AI Studio for Gemini, or OpenAI).
2. Copy `backend/.env.example` to `backend/.env` and set, for example:

   ```
   LLM_PROVIDER=gemini
   LLM_API_KEY=your-key-here
   LLM_MODEL=gemini-2.5-flash
   TRANSCRIBE_MODEL=
   EMBEDDING_MODEL=
   DAILY_SESSION_LIMIT=10
   ```

   …or `LLM_PROVIDER=openai` with `LLM_MODEL=gpt-4o-mini`.
3. Restart the backend and check http://localhost:8000/health shows your
   provider instead of `mock`.

**Voice answers** use the same provider/key: OpenAI transcribes with
Whisper (`TRANSCRIBE_MODEL` empty = `whisper-1`), Gemini transcribes
with `TRANSCRIBE_MODEL` or `LLM_MODEL`. Audio is sent to the provider
and never stored. Recording needs microphone permission and a secure
context (HTTPS in production, `http://localhost:3000` locally works).
In mock mode the record button explains a key is needed and typing
remains fully available.

**Resume-JD matching** uses the same provider/key for embeddings
(`EMBEDDING_MODEL` empty = OpenAI `text-embedding-3-small` / Gemini
`text-embedding-004`, always stored at 768 dimensions — a pgvector
`vector(768)` column on PostgreSQL, JSON text on SQLite). Uploading a
resume stores its embedding; creating an interview with a pasted job
description embeds the JD, computes cosine similarity as the match %,
extracts matched/missing skills with an alias-aware dictionary
(JS = JavaScript, Postgres = PostgreSQL, ...), and biases questions
toward the missing skills. With no API key (or if the embedding call
fails) a deterministic local keyword-hash embedding is used instead —
keyword overlap rather than true semantics, but matching, chips and
question bias all still work offline. If you change `EMBEDDING_MODEL`
later, re-upload your resume so resume and JD vectors come from the
same model. Existing local DB from before this feature: delete
`backend/mock_interview.db` for a fresh start, or keep your data with
`alembic stamp 0002` then `alembic upgrade head` once from `backend/`.

## Coding Interview Mode (Judge0)

Code runs **only on Judge0**, never on this server. Default
`JUDGE0_BASE_URL=https://ce.judge0.com` (public Judge0 CE). For reliable
use, set in `backend/.env` either RapidAPI Judge0 CE:

```
JUDGE0_BASE_URL=https://judge0-ce.p.rapidapi.com
JUDGE0_API_KEY=your-rapidapi-key
```

…or your self-hosted Judge0 URL (+ `JUDGE0_AUTH_TOKEN` if auth is on).
If Judge0 is unreachable/unconfigured, Run/Submit return a clear 503 —
results are never faked. `CODING_DAILY_SESSION_LIMIT` (default 20) caps
new coding sessions per user per day.

## Extras configuration

- Admin dashboard (`/admin`): set `ADMIN_EMAILS=you@example.com` in
  `backend/.env` (comma-separated) and restart.
- Reminder emails: set `SMTP_HOST/SMTP_PORT/SMTP_USERNAME/SMTP_PASSWORD/
  SMTP_FROM`; without them reminders are in-app only and "Email me"
  returns a clear 503.
- Multilingual: pick a language on the new-interview page or in Extras;
  real-LLM mode generates in that language, mock bank is English.
- Voice interview (`/voice`): browser text-to-speech + recording;
  transcription needs the LLM API key as above.

The LLM must return structured JSON, which is validated with Pydantic
(retried once on invalid JSON). If the key is missing or any call fails,
the app silently falls back to mock mode so the demo never breaks.
Never commit `backend/.env` — it is gitignored.

## Use PostgreSQL (Neon) instead of SQLite

1. Create a free database at https://neon.tech and copy its connection
   string.
2. In `backend/.env`, set `DATABASE_URL` to that string, making sure it
   starts with `postgresql+psycopg://` (add `+psycopg` after
   `postgresql` if Neon gives you a plain `postgresql://` URL), e.g.:

   ```
   DATABASE_URL=postgresql+psycopg://user:password@host/dbname?sslmode=require
   ```

3. Apply migrations, then start the backend as usual:

   ```powershell
   cd backend
   venv\Scripts\Activate.ps1
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

   The demo user is seeded on startup once the tables exist. SQLite stays
   the default for local dev and tests; with PostgreSQL the schema is
   managed only by Alembic migrations in `backend/alembic/versions/`.

## Run tests / CI

```powershell
# Backend tests (pytest, LLM HTTP mocked, SQLite)
cd backend
venv\Scripts\Activate.ps1
python -m pytest tests -q

# Frontend tests (Vitest + React Testing Library, API mocked)
cd ..\frontend
npm test

# Frontend production build (includes TypeScript check)
npm run build
```

`npm run test:watch` re-runs frontend tests on file changes while you
develop. Frontend tests live in `frontend/tests/` (ScoreBar, login form,
new-interview topic handling, Nav auth states).

GitHub Actions (`.github/workflows/ci.yml`) runs backend pytest, an
Alembic migration check, frontend tests, and the frontend build on every
push/PR.

## Deploy it live (Neon + Render + Vercel, all free tiers)

Full tick-off checklist: **[DEPLOYMENT.md](DEPLOYMENT.md)**. Summary:

1. **Neon** — create a free PostgreSQL database, copy the connection
   string, and change its scheme to `postgresql+psycopg://…?sslmode=require`.
2. **Render** — New + → Blueprint on this repo (`render.yaml` creates the
   Docker web service from `backend/Dockerfile`); fill in `DATABASE_URL`,
   `LLM_API_KEY`, `CORS_ORIGINS` when prompted. The container runs
   `alembic upgrade head` then uvicorn on `$PORT`; the demo user seeds
   itself on first startup. Health check: `/health`.
3. **Vercel** — import the repo, Root Directory `frontend`, env var
   `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`
   (no trailing slash).
4. **Back to Render** — set `CORS_ORIGINS=https://<your-app>.vercel.app`
   and redeploy, then verify the demo login on the live site.

Live demo: https://ai-mock-interview-seven-ochre.vercel.app ·
Demo login: `demo@mockinterview.test` / `Password123`
(Note: Render's free tier sleeps when idle — the first request after a
break can take ~50 seconds to wake the backend.)

⚠️ Production secrets: `JWT_SECRET` must be a real random secret live
(Render generates one via `render.yaml`); the code default is a
dev-only placeholder. `LLM_API_KEY` / `DATABASE_URL` belong only in
Render's env settings and your local `backend/.env` — never in git,
never in `NEXT_PUBLIC_*` frontend vars.

## Project structure

```
ai-mock-interview/
├── PLAN.md                  # MVP plan
├── TODO.md                  # phased roadmap + Copilot prompts (all steps done; deploy remains)
├── ROADMAP.md               # Phase 1/2/3/4/6/9/10 checklist (all kept phases done)
├── DEPLOYMENT.md            # Neon → Render → Vercel tick-off checklist
├── render.yaml              # Render Blueprint for the backend service
├── .github/
│   ├── muse-instructions.md   # context Copilot reads automatically
│   └── workflows/ci.yml          # backend pytest + frontend tests/build
├── backend/                 # Python + FastAPI
│   ├── Dockerfile           # python:3.12-slim, migrations + uvicorn on $PORT
│   ├── requirements.txt
│   ├── .env.example
│   ├── alembic.ini
│   ├── alembic/             # migrations (tables, resume_text, pgvector matching)
│   ├── app/
│   │   ├── main.py          # app entry, CORS, demo-user seeding
│   │   ├── config.py        # env settings (DATABASE_URL, LLM_*, ...)
│   │   ├── database.py      # SQLAlchemy engine/session
│   │   ├── models.py        # User, InterviewSession, Question, Answer
│   │   ├── schemas.py       # Pydantic request/response models
│   │   ├── security.py      # PBKDF2 password hashing + JWT
│   │   ├── llm.py           # ★ Gemini/OpenAI + mock fallback + embeddings
│   │   ├── matching.py      # skill dictionary, cosine similarity (step 6)
│   │   └── routers/
│   │       ├── auth.py      # /auth/register, /auth/login, /auth/me
│   │       ├── sessions.py  # /sessions, /sessions/{id}/answer, /dashboard
│   │       ├── resume.py    # POST /resume/upload (PDF text extraction)
│   │       └── transcribe.py # POST /transcribe (Whisper/Gemini voice)
│   └── tests/               # pytest: auth, LLM (mocked), limits, dashboard
└── frontend/                # Next.js (App Router) + TypeScript + Tailwind
    ├── package.json
    ├── .env.example
    ├── app/
    │   ├── page.tsx               # landing + demo login
    │   ├── login/ register/       # auth pages
    │   ├── dashboard/             # stats, Recharts charts, weak topics
    │   └── interview/
    │       ├── new/               # create form + resume upload
    │       └── [id]/              # question flow, feedback, final report
    ├── components/          # Nav, ScoreBar, DashboardCharts, VoiceRecorder, MatchCard
    ├── tests/               # Vitest + RTL: ScoreBar, login, new-interview, Nav, report match
    ├── vitest.config.ts     # frontend test config (jsdom, @ alias)
    └── lib/api.ts           # API client + shared types
```

## How it works

1. Register/login (JWT in localStorage) or use the demo account.
2. Optionally upload a resume PDF and/or paste a job description. With
   both, embeddings (pgvector on PostgreSQL, local fallback in mock mode)
   produce a resume-JD match % plus matched/missing skills, and question
   generation is biased toward the missing skills.
3. `backend/app/llm.py: generate_questions()` asks the configured LLM for
   structured-JSON questions tailored to role/topics/difficulty/JD/resume,
   or picks from the mock topic bank (Java, Spring Boot, JavaScript, React,
   Python, SQL, REST API, Data Structures, HR) when no key is configured.
4. Each answer is scored by `evaluate_answer()` on correctness, depth,
   clarity and examples (each /10). A shallow answer inserts a follow-up
   question next (real-LLM mode).
5. Final report + dashboard charts track overall score, per-topic averages
   and weak topics over time.

See [TODO.md](TODO.md) for the roadmap (all feature steps done),
[DEPLOYMENT.md](DEPLOYMENT.md) to put it live, and [PLAN.md](PLAN.md)
for the original MVP plan.
