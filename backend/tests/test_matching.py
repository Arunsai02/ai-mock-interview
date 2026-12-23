"""TODO step 6 tests: pgvector resume-JD matching.

Embeddings, cosine similarity, alias-aware skill extraction, provider
calls (httpx mocked, no real key), local fallback, and the session /
resume-upload integration. Runs on SQLite like the rest of the suite —
the pgvector column type only activates on PostgreSQL.
"""

import io
import uuid

import pymupdf
import pytest

from app import llm, matching
from app.config import settings
from app.database import SessionLocal
from app.models import User


# --- helpers ---------------------------------------------------------------


def _register(client):
    email = f"match-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Match User", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    return headers, email


def _make_pdf_bytes(lines):
    document = pymupdf.open()
    page = document.new_page()
    page.insert_textbox(pymupdf.Rect(72, 72, 520, 720), "\n".join(lines))
    buffer = io.BytesIO()
    document.save(buffer)
    document.close()
    return buffer.getvalue()


def _upload_resume(client, headers, lines):
    response = client.post(
        "/resume/upload",
        headers=headers,
        files={"file": ("resume.pdf", _make_pdf_bytes(lines), "application/pdf")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _create_session(client, headers, **overrides):
    payload = {
        "role": "Java Developer",
        "topics": ["Java"],
        "difficulty": "medium",
        "num_questions": 3,
    }
    payload.update(overrides)
    return client.post("/sessions", headers=headers, json=payload)


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


# --- cosine similarity + skill extraction -----------------------------------


def test_cosine_similarity_math():
    assert matching.cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert matching.cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert matching.cosine_similarity([1.0, 0.0], [-1.0, 0.0]) == pytest.approx(-1.0)
    assert matching.cosine_similarity([3.0, 4.0], [3.0, 4.0]) == pytest.approx(1.0)
    # Degenerate inputs never crash.
    assert matching.cosine_similarity(None, [1.0]) == 0.0
    assert matching.cosine_similarity([], []) == 0.0
    assert matching.cosine_similarity([0.0, 0.0], [1.0, 1.0]) == 0.0
    # Mismatched lengths compare over the shared prefix.
    assert matching.cosine_similarity([1.0, 0.0, 99.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert matching.match_score_percent([1.0, 0.0], [1.0, 0.0]) == 100.0
    assert matching.match_score_percent(None, [1.0]) is None


def test_skill_extraction_aliases_and_dedupe():
    skills = matching.extract_skills(
        "Strong JS and JavaScript, Postgres + PostgreSQL, Node, k8s, RESTful APIs"
    )
    assert skills == ["JavaScript", "PostgreSQL", "Node.js", "Kubernetes", "REST APIs"]
    # "Java" must not match inside "JavaScript".
    assert matching.extract_skills("JavaScript only") == ["JavaScript"]
    assert matching.extract_skills("Java and Spring Boot") == ["Java", "Spring Boot"]
    assert matching.extract_skills("") == []
    assert matching.extract_skills(None) == []


def test_compare_skills_matched_and_missing():
    matched, missing = matching.compare_skills(
        "Java developer with Spring Boot, React and Postgres experience",
        "We need Java, Spring Boot, Docker, Kubernetes and PostgreSQL",
    )
    assert matched == ["Java", "Spring Boot", "PostgreSQL"]
    assert missing == ["Docker", "Kubernetes"]
    assert matching.compare_skills(None, "Java Docker") == ([], ["Java", "Docker"])
    assert matching.compare_skills("Java", None) == ([], [])


# --- embeddings: local fallback + providers (mocked HTTP) -------------------


def test_local_embedding_deterministic_and_similarity_ordering():
    first = llm.local_embedding("Java Spring Boot PostgreSQL REST APIs")
    second = llm.local_embedding("Java Spring Boot PostgreSQL REST APIs")
    assert first == second
    assert len(first) == llm.EMBEDDING_DIMENSIONS == 768
    related = llm.local_embedding("Spring Boot Java developer with PostgreSQL")
    unrelated = llm.local_embedding("cooking recipes gardening travel photography")
    assert matching.cosine_similarity(first, related) > matching.cosine_similarity(
        first, unrelated
    )


def test_embed_text_mock_mode_uses_local_fallback(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "mock")
    monkeypatch.setattr(settings, "llm_api_key", "")
    assert llm.embed_text("Java Docker") == llm.local_embedding("Java Docker")


def test_openai_embedding_success(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "embedding_model", "")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _FakeResponse({"data": [{"embedding": [0.5] * 1536}]})

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    vector = llm.embed_text("Java Spring Boot")
    assert len(vector) == 768  # truncated/padded + normalised to column size
    assert "api.openai.com/v1/embeddings" in calls[0][0]
    assert calls[0][1]["json"]["model"] == "text-embedding-3-small"
    assert calls[0][1]["json"]["dimensions"] == 768


def test_gemini_embedding_success(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "embedding_model", "")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _FakeResponse({"embedding": {"values": [0.25] * 768}})

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    vector = llm.embed_text("Java Spring Boot")
    assert len(vector) == 768
    assert "text-embedding-004:embedContent" in calls[0][0]
    assert calls[0][1]["json"]["outputDimensionality"] == 768


def test_embedding_provider_failure_falls_back_to_local(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")

    def failing_post(url, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(llm.httpx, "post", failing_post)
    assert llm.embed_text("Java Docker") == llm.local_embedding("Java Docker")


# --- integration: resume upload + session creation ---------------------------


def test_resume_upload_stores_embedding(client):
    headers, email = _register(client)
    body = _upload_resume(
        client, headers, ["Java Developer", "Spring Boot, React, PostgreSQL"]
    )
    assert body["embedding_stored"] is True

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).one()
        assert user.resume_embedding is not None
        assert len(user.resume_embedding) == 768
    finally:
        db.close()


def test_session_with_resume_and_jd_returns_match_data(client):
    headers, _email = _register(client)
    _upload_resume(
        client,
        headers,
        [
            "Java Developer with Spring Boot and React",
            "Built REST APIs with PostgreSQL and Git",
        ],
    )
    response = _create_session(
        client,
        headers,
        job_description=(
            "Hiring a Java developer: Java, Spring Boot, PostgreSQL, "
            "Docker, Kubernetes and JavaScript required."
        ),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["match_score"] is not None
    assert 0 <= body["match_score"] <= 100
    assert body["matched_skills"] == ["Java", "Spring Boot", "PostgreSQL"]
    assert body["missing_skills"] == ["Docker", "Kubernetes", "JavaScript"]
    # Questions are biased toward the gap: first question targets a
    # missing skill even though the chosen topic was Java.
    topics = [q["topic"] for q in body["questions"]]
    assert topics[0] in {"Docker", "Kubernetes", "JavaScript"}
    assert "Kubernetes" in topics or "Docker" in topics

    # Report/detail and history summary expose the same match fields.
    detail = client.get(f"/sessions/{body['id']}", headers=headers).json()
    assert detail["match_score"] == body["match_score"]
    assert detail["missing_skills"] == body["missing_skills"]
    history = client.get("/sessions", headers=headers).json()
    assert history[0]["match_score"] == body["match_score"]


def test_session_without_resume_or_jd_has_null_match(client):
    headers, _email = _register(client)
    # No JD at all.
    body = _create_session(client, headers).json()
    assert body["match_score"] is None
    assert body["matched_skills"] == []
    assert body["missing_skills"] == []
    # JD but no resume on file: still works, match stays null.
    body = _create_session(
        client, headers, job_description="Java, Docker, Kubernetes"
    ).json()
    assert body["match_score"] is None
    assert body["matched_skills"] == []
    assert body["missing_skills"] == []


def test_old_resume_without_embedding_gets_one_lazily(client):
    headers, email = _register(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).one()
        user.resume_text = "Python FastAPI Docker developer"
        user.resume_embedding = None  # pre-step-6 resume
        db.commit()
    finally:
        db.close()

    body = _create_session(
        client,
        headers,
        topics=["Python"],
        job_description="Python, FastAPI, Docker, AWS",
    ).json()
    assert body["match_score"] is not None
    assert body["matched_skills"] == ["Python", "FastAPI", "Docker"]
    assert body["missing_skills"] == ["AWS"]

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).one()
        assert user.resume_embedding is not None
        assert len(user.resume_embedding) == 768
    finally:
        db.close()
