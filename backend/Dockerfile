# Backend image for Render (or any Docker host).
# Build context is the backend/ folder:
#   docker build -t ai-mock-interview-api backend/
#   docker run -p 8000:8000 -e DATABASE_URL=... ai-mock-interview-api
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Install dependencies first so this layer is cached between code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code + Alembic migrations (needed at container start).
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini .

# Run as a non-root user.
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Apply DB migrations, then start the API.
# Render injects $PORT; default to 8000 for local `docker run`.
# NOTE: sh -c is required so ${PORT} is expanded at container start.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
