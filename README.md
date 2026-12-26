# AI Mock Interview Platform

AI-powered interview preparation: personalized mock interviews, resume–job
description matching, coding practice, and performance tracking in one place.

**Live demo:** https://ai-mock-interview-seven-ochre.vercel.app

**Demo account:** `demo@mockinterview.test` / `Password123`

![AI Mock Interview dashboard](docs/dashboard.png)

> The backend runs on Render's free tier and may take ~50 seconds to wake up
> after inactivity. The live demo runs in mock mode (built-in question bank +
> heuristic scoring, no API key needed). Add a Gemini or OpenAI key locally
> to enable real LLM-generated questions and evaluation, with automatic
> fallback to mock mode if an LLM call fails.

## Highlights

- **Personalized mock interviews** — pick a role, topics, and difficulty,
  optionally upload a resume and paste a job description, then answer
  questions one at a time with per-answer feedback on correctness, depth,
  clarity, and examples, plus a final performance report.
- **Resume–JD matching** — resume PDF text extraction (PyMuPDF), skill
  extraction, and a match percentage using embedding cosine similarity
  (pgvector on PostgreSQL), with matched/missing skills and interview
  questions biased toward the gaps. A local keyword-based fallback keeps
  this working without an API key.
- **Coding interview mode** — Java, Python, JavaScript, and C++ problems in
  a Monaco editor, executed through the Judge0 API against test cases, with
  progressive hints and attempt history.
- **ATS resume analyzer** — section/skill detection, weak-bullet and
  missing-keyword checks against job descriptions, improvement suggestions,
  and a downloadable PDF report.
- **Learning roadmap + analytics** — 7-day and 30-day study plans generated
  from weak topics, score trends over time, per-topic and per-skill
  averages, and downloadable reports.

Also included: voice answers with speech analysis (filler words, pace,
clarity score; audio is not stored), a RAG-style question bank with semantic
search, company-specific prep (Infosys, TCS, Amazon, Google, Microsoft,
Flipkart, startups), daily challenges, bookmarks, and an admin dashboard.

## Tech Stack

| Area | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, SQLAlchemy, Alembic, JWT auth |
| Database | PostgreSQL (Neon) + pgvector in production, SQLite locally |
| AI | Google Gemini / OpenAI (LLM, embeddings, transcription), mock-mode fallback |
| Code execution | Judge0 API, Monaco Editor |
| Testing / CI | Pytest, Vitest, React Testing Library, GitHub Actions, Docker |
| Deployment | Vercel (frontend), Render (backend), Neon (database) |

## Architecture

```text
Next.js frontend (Vercel)
        │  REST API + JWT
FastAPI backend (Render)
        ├── Interview / resume / transcription routers
        ├── LLM layer: Gemini or OpenAI, mock fallback
        ├── Resume–JD matching: embeddings + cosine similarity
        └── Judge0 for sandboxed code execution
PostgreSQL + pgvector (Neon)  ·  SQLite for local development
```

## Run Locally

Prerequisites: Python 3.11+, Node.js 20+.

```bash
git clone https://github.com/Arunsai02/ai-mock-interview.git
cd ai-mock-interview
```

Backend (terminal 1):

```powershell
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (terminal 2):

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 and click **Try the Demo**. No API key or database
setup is required locally — SQLite is initialized automatically and the demo
account is seeded on startup. API docs: http://localhost:8000/docs

<details>
<summary><strong>Optional configuration</strong> (real LLM, Judge0, PostgreSQL, admin, email)</summary>

Copy `backend/.env.example` to `backend/.env` and configure as needed:

```env
# Real LLM (Gemini example; OpenAI also supported)
LLM_PROVIDER=gemini
LLM_API_KEY=your-api-key
LLM_MODEL=gemini-2.5-flash

# Code execution (defaults to the public Judge0 CE service)
JUDGE0_BASE_URL=https://judge0-ce.p.rapidapi.com
JUDGE0_API_KEY=your-rapidapi-key

# PostgreSQL instead of SQLite (then run: alembic upgrade head)
DATABASE_URL=postgresql+psycopg://user:password@host/dbname?sslmode=require

# Admin dashboard access (comma-separated)
ADMIN_EMAILS=you@example.com

# Email reminders (optional; in-app reminders work without SMTP)
SMTP_HOST=
SMTP_PORT=
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM=
```

Check the active LLM provider at http://localhost:8000/health. If Judge0 is
unavailable, code execution returns an error rather than fake results.

Production notes: use a strong unique `JWT_SECRET`, keep API keys and
database credentials in server-side environment variables only, never commit
`.env`, and configure CORS for your frontend origin. See
[DEPLOYMENT.md](DEPLOYMENT.md) for the full deployment guide.

</details>

## Tests

```powershell
cd backend
python -m pytest tests -q

cd ../frontend
npm test
npm run build
```

GitHub Actions CI runs backend tests, Alembic migration checks, frontend
tests, and the frontend production build on every push.

## Project Structure

```text
ai-mock-interview/
├── .github/workflows/ci.yml
├── backend/
│   ├── app/            # FastAPI app: routers, models, LLM + matching layers
│   ├── alembic/        # Database migrations
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/            # Next.js pages
│   ├── components/
│   ├── lib/
│   └── tests/
├── render.yaml
├── DEPLOYMENT.md
└── README.md
```

---

Built to help candidates prepare smarter, identify skill gaps, and approach
interviews with confidence.
