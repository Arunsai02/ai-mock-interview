"""Auth + full session flow tests."""


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_demo_login(client):
    response = client.post(
        "/auth/login",
        json={"email": "demo@mockinterview.test", "password": "Password123"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["user"]["email"] == "demo@mockinterview.test"


def test_register_duplicate_email_rejected(client, auth_headers):
    response = client.post(
        "/auth/register",
        json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "Password123",
        },
    )
    assert response.status_code == 409


def test_login_wrong_password_rejected(client):
    response = client.post(
        "/auth/login",
        json={"email": "demo@mockinterview.test", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_me_requires_auth(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_token(client, auth_headers):
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "test@example.com"


def test_full_interview_flow(client, auth_headers):
    # Create a 3-question interview.
    response = client.post(
        "/sessions",
        headers=auth_headers,
        json={
            "role": "Java Developer",
            "topics": ["Java", "SQL"],
            "difficulty": "medium",
            "job_description": "Java, Spring Boot, REST APIs, MySQL",
            "num_questions": 3,
        },
    )
    assert response.status_code == 201, response.text
    session = response.json()
    assert session["status"] == "in_progress"
    assert session["total_questions"] == 3
    assert session["current_question"] is not None
    # Grading metadata must not leak to the frontend.
    assert "expected_keywords" not in session["current_question"]

    session_id = session["id"]
    question = session["current_question"]

    # Answer every question; the last one completes the session.
    for i in range(3):
        response = client.post(
            f"/sessions/{session_id}/answer",
            headers=auth_headers,
            json={
                "question_id": question["id"],
                "answer_text": (
                    "First, I would explain the core concept clearly because "
                    "the interviewer wants reasoning. For example, in my project "
                    "I used this approach and it worked well. However, there is "
                    "a trade-off to consider, so I would mention that too. "
                    "In summary, the key points matter most."
                ),
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        evaluation = body["evaluation"]
        for field in ("correctness", "depth", "clarity", "examples"):
            assert 0 <= evaluation[field] <= 10
        assert evaluation["strengths"]
        assert evaluation["ideal_answer_outline"]
        assert body["answered_questions"] == i + 1
        question = body["next_question"]

    assert question is None
    assert body["session_status"] == "completed"
    assert body["overall_score"] is not None

    # Report view.
    response = client.get(f"/sessions/{session_id}", headers=auth_headers)
    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "completed"
    assert report["overall_score"] == body["overall_score"]
    assert all(q["answer"] is not None for q in report["questions"])

    # Answering a completed session is rejected.
    response = client.post(
        f"/sessions/{session_id}/answer",
        headers=auth_headers,
        json={"question_id": report["questions"][0]["id"], "answer_text": "again"},
    )
    assert response.status_code == 409

    # History + dashboard include the session.
    response = client.get("/sessions", headers=auth_headers)
    assert response.status_code == 200
    assert any(s["id"] == session_id for s in response.json())

    response = client.get("/dashboard", headers=auth_headers)
    assert response.status_code == 200
    dashboard = response.json()
    assert dashboard["completed_sessions"] >= 1
    assert dashboard["average_score"] is not None


def test_cannot_access_other_users_session(client, auth_headers):
    response = client.post(
        "/sessions",
        headers=auth_headers,
        json={"role": "React Developer", "topics": ["React"], "num_questions": 1},
    )
    session_id = response.json()["id"]

    other = client.post(
        "/auth/register",
        json={
            "name": "Other User",
            "email": "other@example.com",
            "password": "Password123",
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    response = client.get(f"/sessions/{session_id}", headers=other_headers)
    assert response.status_code == 404
