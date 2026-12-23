"""TODO steps 1/3/4/7 tests: real-LLM integration (HTTP mocked), daily
session limit, ownership isolation, validation, dashboard aggregation,
mock scoring quality, follow-up insertion and resume PDF upload.

No real API key is used: httpx.post is monkeypatched, which is exactly
how the Gemini/OpenAI calls are exercised without spending money.
"""

import io
import json
import uuid

import pymupdf
import pytest

from app import llm
from app.config import settings


# --- helpers ---------------------------------------------------------------

def _register(client, name="Extra User"):
    email = f"user-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_session(client, headers, **overrides):
    payload = {
        "role": "Java Developer",
        "topics": ["Java"],
        "difficulty": "medium",
        "num_questions": 1,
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


def _gemini_response(text):
    return _FakeResponse(
        {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    )


def _openai_response(text):
    return _FakeResponse({"choices": [{"message": {"content": text}}]})


@pytest.fixture
def gemini_mode(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "llm_model", "gemini-test-model")


# --- Step 1: real LLM integration (mocked HTTP) -----------------------------

def test_llm_mode_mock_without_key(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_api_key", "")
    assert llm.llm_mode() == "mock"


def test_gemini_generate_questions_success(monkeypatch, gemini_mode):
    payload = {
        "questions": [
            {
                "question_text": "How does HashMap handle collisions?",
                "topic": "Java",
                "expected_keywords": ["bucket", "equals"],
                "ideal_answer_outline": "Buckets, linked list/tree, equals().",
            },
            {
                "question_text": "Interface vs abstract class?",
                "topic": "Java",
                "expected_keywords": ["contract"],
                "ideal_answer_outline": "Contract vs shared state.",
            },
        ]
    }
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _gemini_response(json.dumps(payload))

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    questions = llm.generate_questions(
        "Java Developer", ["Java"], "hard", "Java + Spring Boot JD", 2
    )
    assert len(questions) == 2
    assert questions[0].expected_keywords == ["bucket", "equals"]
    assert "gemini-test-model" in calls[0][0]
    # JD must be in the prompt so questions are tailored to it.
    assert "Java + Spring Boot JD" in json.dumps(calls[0][1]["json"])


def test_openai_evaluate_shallow_answer_gets_follow_up(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "llm_model", "")
    payload = {
        "correctness": 3,
        "depth": 2,
        "clarity": 5,
        "examples": 1,
        "strengths": ["Tried"],
        "gaps": ["Too shallow"],
        "ideal_answer_outline": "Explain buckets and collisions.",
        "follow_up_question": None,  # LLM omitted it; we must add one
        "weak_topics": ["Java"],
    }
    monkeypatch.setattr(
        llm.httpx, "post", lambda url, **kw: _openai_response(json.dumps(payload))
    )
    result = llm.evaluate_answer(
        "How does HashMap work?", "Java", ["bucket"], "outline", "It stores stuff."
    )
    assert result.correctness == 3
    assert result.follow_up_question  # shallow answer -> follow-up guaranteed


def test_invalid_json_retried_once_then_succeeds(monkeypatch, gemini_mode):
    valid = {
        "correctness": 8,
        "depth": 7,
        "clarity": 8,
        "examples": 6,
        "strengths": ["Good"],
        "gaps": [],
        "ideal_answer_outline": "outline",
        "follow_up_question": None,
        "weak_topics": [],
    }
    responses = [_gemini_response("not json at all"), _gemini_response(json.dumps(valid))]
    calls = {"count": 0}

    def fake_post(url, **kwargs):
        response = responses[calls["count"]]
        calls["count"] += 1
        return response

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    result = llm.evaluate_answer("Q?", "Java", [], "", "A solid answer.")
    assert result.correctness == 8
    assert calls["count"] == 2


def test_llm_failure_falls_back_to_mock(monkeypatch, gemini_mode):
    def failing_post(url, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(llm.httpx, "post", failing_post)
    questions = llm.generate_questions("Java Developer", ["Java"], "easy", None, 3)
    assert len(questions) == 3  # mock question bank kicked in
    result = llm.evaluate_answer(
        "Explain interfaces", "Java", ["interface", "contract"], "outline",
        "An interface is a contract. For example, in my project I used "
        "interfaces because they allow multiple inheritance of type. "
        "However, abstract classes share state, so there is a trade-off.",
    )
    assert result.correctness > 5  # heuristic scoring still works


def test_daily_session_limit_enforced(client, monkeypatch):
    monkeypatch.setattr(settings, "daily_session_limit", 2)
    headers = _register(client)
    assert _create_session(client, headers).status_code == 201
    assert _create_session(client, headers).status_code == 201
    response = _create_session(client, headers)
    assert response.status_code == 429
    assert "Daily limit" in response.json()["detail"]


# --- Step 7: ownership, validation, dashboard, scoring ----------------------

def test_answer_submission_ownership_isolation(client):
    owner = _register(client)
    session = _create_session(client, owner).json()
    intruder = _register(client)
    response = client.post(
        f"/sessions/{session['id']}/answer",
        headers=intruder,
        json={
            "question_id": session["current_question"]["id"],
            "answer_text": "Trying to answer someone else's interview.",
        },
    )
    assert response.status_code == 404


def test_invalid_difficulty_and_question_count_rejected(client):
    headers = _register(client)
    assert _create_session(client, headers, difficulty="impossible").status_code == 422
    assert _create_session(client, headers, num_questions=0).status_code == 422
    assert _create_session(client, headers, num_questions=16).status_code == 422


def _complete_session(client, headers, topic, answer_text):
    session = _create_session(client, headers, topics=[topic]).json()
    response = client.post(
        f"/sessions/{session['id']}/answer",
        headers=headers,
        json={
            "question_id": session["current_question"]["id"],
            "answer_text": answer_text,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["session_status"] == "completed"
    return response.json()


def test_dashboard_multiple_sessions_weak_topics_and_topic_averages(client):
    headers = _register(client)
    _complete_session(client, headers, "Java", "I do not know.")
    _complete_session(client, headers, "Java", "No idea about this.")
    _complete_session(
        client,
        headers,
        "SQL",
        "First, an inner join returns matching rows because both tables must "
        "match, however a left join keeps all left rows with null values. "
        "For example, in my project I used a left join to list users and "
        "their optional orders. In summary, join choice depends on whether "
        "unmatched rows matter.",
    )

    dashboard = client.get("/dashboard", headers=headers).json()
    assert dashboard["total_sessions"] == 3
    assert dashboard["completed_sessions"] == 3
    assert dashboard["average_score"] is not None
    assert len(dashboard["recent_scores"]) == 3

    weak = {item["topic"]: item["count"] for item in dashboard["weak_topics"]}
    assert weak.get("Java", 0) == 2  # both weak Java answers aggregated

    averages = {item["topic"]: item for item in dashboard["topic_averages"]}
    assert averages["Java"]["answers"] == 2
    assert averages["SQL"]["answers"] == 1
    assert averages["SQL"]["average_score"] > averages["Java"]["average_score"]


def test_mock_scoring_strong_answer_beats_weak_answer(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "mock")
    kwargs = dict(
        question_text="Explain interface vs abstract class in Java.",
        topic="Java",
        expected_keywords=["interface", "abstract", "contract", "default method"],
        ideal_answer_outline="Interface is a contract; abstract class shares state.",
    )
    weak = llm.evaluate_answer(answer_text="They are similar.", **kwargs)
    strong = llm.evaluate_answer(
        answer_text=(
            "First, an interface is a contract that a class implements, and a "
            "class can implement many interfaces, including default method "
            "implementations. However, an abstract class provides shared "
            "state and partial implementation with single inheritance. For "
            "example, in my project I used an interface for payment providers "
            "because each provider had a different implementation. In summary, "
            "choose an interface for capability and an abstract class for "
            "shared base behaviour; there is a trade-off between flexibility "
            "and code reuse."
        ),
        **kwargs,
    )
    weak_avg = (weak.correctness + weak.depth + weak.clarity + weak.examples) / 4
    strong_avg = (
        strong.correctness + strong.depth + strong.clarity + strong.examples
    ) / 4
    assert strong_avg > weak_avg + 2
    assert strong.weak_topics == []
    assert weak.weak_topics == ["Java"]


def test_follow_up_question_inserted_and_answerable(client, monkeypatch):
    headers = _register(client)
    session = _create_session(client, headers).json()

    def shallow_evaluation(**kwargs):
        return llm.EvaluationResult(
            correctness=3,
            depth=2,
            clarity=4,
            examples=1,
            strengths=["Attempted"],
            gaps=["Too shallow"],
            ideal_answer_outline="Go deeper.",
            follow_up_question="Can you explain that with a concrete example?",
            weak_topics=["Java"],
        )

    monkeypatch.setattr(llm, "evaluate_answer", shallow_evaluation)
    response = client.post(
        f"/sessions/{session['id']}/answer",
        headers=headers,
        json={
            "question_id": session["current_question"]["id"],
            "answer_text": "Short answer.",
        },
    )
    body = response.json()
    assert body["follow_up_question"] == "Can you explain that with a concrete example?"
    assert body["session_status"] == "in_progress"  # follow-up still to answer
    assert body["total_questions"] == 2
    assert body["next_question"]["is_follow_up"] is True

    # Answering the follow-up completes the session (no infinite follow-ups).
    response = client.post(
        f"/sessions/{session['id']}/answer",
        headers=headers,
        json={
            "question_id": body["next_question"]["id"],
            "answer_text": "A much deeper answer with an example.",
        },
    )
    assert response.json()["session_status"] == "completed"
    assert response.json()["follow_up_question"] is None


# --- Step 4: resume PDF upload ----------------------------------------------

def _make_pdf_bytes(text="Arun Sai - Java Developer. BookLoop project with React."):
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    buffer = io.BytesIO()
    document.save(buffer)
    document.close()
    return buffer.getvalue()


def test_resume_upload_extracts_text(client):
    headers = _register(client)
    response = client.post(
        "/resume/upload",
        headers=headers,
        files={"file": ("resume.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["character_count"] > 20
    assert "BookLoop" in body["preview"]

    me = client.get("/auth/me", headers=headers).json()
    assert me["has_resume"] is True


def test_resume_upload_validation(client):
    headers = _register(client)
    # Wrong content type.
    response = client.post(
        "/resume/upload",
        headers=headers,
        files={"file": ("resume.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
    # PDF content type but not actually a PDF.
    response = client.post(
        "/resume/upload",
        headers=headers,
        files={"file": ("resume.pdf", b"not a pdf", "application/pdf")},
    )
    assert response.status_code == 400
    # Unauthenticated.
    response = client.post(
        "/resume/upload",
        files={"file": ("resume.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 401
