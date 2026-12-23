"""ROADMAP Phase 9 tests: Interview Analytics and Reporting."""

import uuid

import pymupdf


def _register(client):
    email = f"analytics-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Analyst", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _complete_interview(client, headers, answer):
    session = client.post(
        "/sessions", headers=headers,
        json={"role": "Java Developer", "topics": ["Java"],
              "difficulty": "easy", "num_questions": 1},
    ).json()
    question = session["current_question"]
    client.post(
        f"/sessions/{session['id']}/answer", headers=headers,
        json={"question_id": question["id"], "answer_text": answer},
    )
    return session


def test_analytics_empty_and_validation(client):
    headers = _register(client)
    data = client.get("/analytics", headers=headers).json()
    assert data["total_sessions"] == 0
    assert data["latest_vs_previous"] is None
    assert client.get("/analytics?days=7", headers=headers).status_code == 422
    assert client.get("/analytics").status_code == 401


def test_analytics_comparison_skills_and_windows(client):
    headers = _register(client)
    _complete_interview(client, headers, "I don't know.")
    _complete_interview(
        client, headers,
        "First, an interface is a contract and a class can implement many "
        "interfaces, while an abstract class gives partial implementation "
        "with shared state and single inheritance. For example in my "
        "project I used an interface for payment methods because default "
        "methods let us add behaviour without breaking implementations. "
        "However abstract classes are better when subclasses share code. "
        "In summary, interface for capability, abstract class for shared "
        "base behaviour and trade-offs matter.",
    )
    # Coding + speech signals.
    coding = client.post(
        "/coding/sessions", headers=headers,
        json={"role": "Java Developer", "skills": ["Arrays"],
              "language": "java", "difficulty": "easy"},
    ).json()
    assert coding["id"]
    client.post(
        "/speech/analyze", headers=headers,
        json={"transcript": "First, closures remember variables. For example a counter.",
              "duration_seconds": 15},
    )

    data = client.get("/analytics?days=30", headers=headers).json()
    assert data["completed_sessions"] == 2
    assert data["latest_vs_previous"]["previous"] is not None
    assert data["latest_vs_previous"]["score_delta"] is not None
    assert len(data["score_series"]) == 2
    assert any(item["topic"] == "Java" for item in data["skill_performance"])
    assert data["coding"]["sessions"] == 1
    assert data["communication"]["analyses"] == 1

    ninety = client.get("/analytics?days=90", headers=headers).json()
    assert ninety["window_days"] == 90
    assert ninety["completed_sessions"] == 2


def test_analytics_pdf_report(client):
    headers = _register(client)
    _complete_interview(client, headers, "An interface is a contract.")
    response = client.get("/analytics/report.pdf?days=30", headers=headers)
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    with pymupdf.open(stream=response.content, filetype="pdf") as doc:
        text = "".join(page.get_text() for page in doc)
    assert "Interview Analytics Report" in text
    assert "Coding performance" in text
    assert "Communication" in text
