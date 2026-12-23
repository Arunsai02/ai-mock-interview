"""App settings, read from environment variables (see backend/.env.example).

A local ``backend/.env`` file is loaded if present (via python-dotenv).
Real environment variables always win over ``.env`` values, which keeps
tests and hosted deployments (Render etc.) in control.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class Settings:
    # SQLite by default so the project runs with zero setup locally.
    # Set DATABASE_URL to a PostgreSQL URL (Neon/Supabase/Render) and run
    # `alembic upgrade head` to use Postgres instead (see README).
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./mock_interview.db")
    jwt_secret: str = os.getenv("JWT_SECRET", "dev-only-secret-change-in-production")
    jwt_expire_days: int = int(os.getenv("JWT_EXPIRE_DAYS", "7"))
    # Comma-separated list, e.g. "https://my-app.vercel.app,http://localhost:3000"
    # (whitespace around entries is ignored). Set this to your Vercel domain
    # in production — see DEPLOYMENT.md.
    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
        if origin.strip()
    ]

    # --- Real LLM (TODO step 1) -------------------------------------------
    # LLM_PROVIDER: "gemini" (or "google"), "openai", or "mock".
    # With no API key (or provider=mock) the app uses the built-in mock
    # question bank + heuristic scoring, so the demo never breaks.
    llm_provider: str = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
    llm_model: str = os.getenv("LLM_MODEL", "").strip()
    # Per-user cap on new interview sessions per UTC day. Protects a paid
    # LLM API key from runaway cost when the demo is public.
    daily_session_limit: int = int(os.getenv("DAILY_SESSION_LIMIT", "10"))
    # Voice transcription model (TODO step 5). Empty = provider default:
    # OpenAI "whisper-1"; Gemini falls back to LLM_MODEL / its default.
    transcribe_model: str = os.getenv("TRANSCRIBE_MODEL", "").strip()
    # Embedding model for resume-JD matching (TODO step 6). Empty =
    # provider default: OpenAI "text-embedding-3-small", Gemini
    # "text-embedding-004". Vectors are always stored at 768 dimensions
    # (see llm.EMBEDDING_DIMENSIONS) to match the pgvector column; in
    # mock mode / on provider failure a deterministic local fallback
    # embedding is used so matching still works with no API key.
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "").strip()

    # --- Coding Interview Mode (ROADMAP Phase 1) --------------------------
    # Code is executed ONLY by Judge0, never locally on this server.
    # Default is the public Judge0 CE endpoint; for reliable/production use
    # point JUDGE0_BASE_URL at your own Judge0 or the RapidAPI Judge0 CE
    # endpoint (https://judge0-ce.p.rapidapi.com) and set JUDGE0_API_KEY
    # (+ JUDGE0_API_HOST if it differs from the base URL host). Self-hosted
    # Judge0 with auth uses JUDGE0_AUTH_TOKEN (X-Auth-Token header).
    # Set JUDGE0_BASE_URL="" to disable execution (clear 503 in the UI).
    judge0_base_url: str = os.getenv(
        "JUDGE0_BASE_URL", "https://ce.judge0.com"
    ).strip().rstrip("/")
    judge0_api_key: str = os.getenv("JUDGE0_API_KEY", "").strip()
    judge0_api_host: str = os.getenv("JUDGE0_API_HOST", "").strip()
    judge0_auth_token: str = os.getenv("JUDGE0_AUTH_TOKEN", "").strip()
    judge0_timeout_seconds: float = float(
        os.getenv("JUDGE0_TIMEOUT_SECONDS", "30")
    )
    # Optional JSON override of Judge0 language ids, e.g.
    # {"java": 62, "python": 71, "javascript": 63, "cpp": 54}
    judge0_language_ids: str = os.getenv("JUDGE0_LANGUAGE_IDS", "").strip()
    # Per-user cap on new coding sessions per UTC day.
    coding_daily_session_limit: int = int(
        os.getenv("CODING_DAILY_SESSION_LIMIT", "20")
    )

    # --- Additional Features (ROADMAP Phase 10) ---------------------------
    # Comma-separated emails granted the admin dashboard.
    admin_emails: list[str] = [
        e.strip().lower()
        for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()
    ]
    # Optional SMTP for reminder emails. Without these, reminders are
    # in-app only and the send endpoint returns a clear 503.
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from: str = os.getenv("SMTP_FROM", "").strip()

    # Seeded demo account so recruiters (and you) can try the app instantly.
    demo_name: str = "Demo User"
    demo_email: str = "demo@mockinterview.test"
    demo_password: str = "Password123"


settings = Settings()
