"""ROADMAP Phase 10 tests: Additional Features."""

import uuid
from datetime import datetime, timedelta, timezone

from app.config import settings


def _register(client, email=None):
    email = email or f"extra-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Extra User", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}, email


def test_companies_and_detail(client):
    headers, _ = _register(client)
    companies = client.get("/extras/companies", headers=headers).json()
    slugs = {c["slug"] for c in companies}
    assert {"infosys", "amazon", "google"} <= slugs
    detail = client.get("/extras/companies/infosys", headers=headers).json()
    assert detail["name"] == "Infosys"
    assert detail["questions"]
    assert client.get("/extras/companies/nope", headers=headers).status_code == 404


def test_daily_challenge_complete_idempotent(client):
    headers, _ = _register(client)
    challenge = client.get("/extras/daily-challenge", headers=headers).json()
    assert challenge["title"] and challenge["completed"] is False
    done = client.post("/extras/daily-challenge/complete", headers=headers).json()
    assert done["completed"] is True and done["total_completed"] == 1
    again = client.post("/extras/daily-challenge/complete", headers=headers).json()
    assert again["total_completed"] == 1


def test_bookmarks_crud_isolation(client):
    owner, _ = _register(client)
    other, _ = _register(client)
    created = client.post(
        "/extras/bookmarks", headers=owner,
        json={"question_text": "Explain HashMap internals?",
              "topic": "Java", "category": "Technical"},
    )
    assert created.status_code == 201, created.text
    bookmark_id = created.json()["id"]
    assert len(client.get("/extras/bookmarks", headers=owner).json()) == 1
    assert client.get("/extras/bookmarks", headers=other).json() == []
    assert client.delete(
        f"/extras/bookmarks/{bookmark_id}", headers=other
    ).status_code == 404
    assert client.delete(
        f"/extras/bookmarks/{bookmark_id}", headers=owner
    ).status_code == 200


def test_session_replay_and_language(client):
    headers, _ = _register(client)
    session = client.post(
        "/sessions", headers=headers,
        json={"role": "Java Developer", "topics": ["Java"],
              "difficulty": "easy", "num_questions": 1, "language": "Telugu"},
    ).json()
    question = session["current_question"]
    client.post(
        f"/sessions/{session['id']}/answer", headers=headers,
        json={"question_id": question["id"],
              "answer_text": "An interface is a contract."},
    )
    replay = client.get(
        f"/extras/sessions/{session['id']}/replay", headers=headers
    ).json()
    assert replay["language"] == "Telugu"
    assert replay["transcript"][0]["answer_text"]
    other, _ = _register(client)
    assert client.get(
        f"/extras/sessions/{session['id']}/replay", headers=other
    ).status_code == 404

    languages = client.get("/extras/languages", headers=headers).json()
    assert "Telugu" in languages["languages"]
    updated = client.patch(
        "/extras/language", headers=headers,
        json={"preferred_language": "Hindi"},
    ).json()
    assert updated["preferred_language"] == "Hindi"


def test_reminders_and_email_honest_503(client, monkeypatch):
    headers, _ = _register(client)
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    reminder = client.post(
        "/extras/reminders", headers=headers,
        json={"title": "Practice coding", "message": "One problem",
              "remind_at": past.isoformat(), "channel": "in_app"},
    )
    assert reminder.status_code == 201, reminder.text
    assert reminder.json()["due"] is True
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_from", "")
    send = client.post(
        f"/extras/reminders/{reminder.json()['id']}/send-email", headers=headers
    )
    assert send.status_code == 503
    assert "SMTP" in send.json()["detail"]
    done = client.patch(
        f"/extras/reminders/{reminder.json()['id']}/done", headers=headers
    ).json()
    assert done["status"] == "done" and done["due"] is False


def test_admin_dashboard_access(client, monkeypatch):
    headers, _ = _register(client)
    assert client.get("/extras/admin/stats", headers=headers).status_code == 403
    admin_email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    monkeypatch.setattr(settings, "admin_emails", [admin_email])
    admin_headers, _ = _register(client, email=admin_email)
    stats = client.get("/extras/admin/stats", headers=admin_headers)
    assert stats.status_code == 200, stats.text
    assert stats.json()["users"] >= 2
    assert stats.json()["bank_questions"] >= 25
    me = client.get("/auth/me", headers=admin_headers).json()
    assert me["is_admin"] is True
