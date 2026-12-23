"""ROADMAP Phase 6 tests: RAG question bank."""

import uuid


def _register(client):
    email = f"rag-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "RAG User", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_bank_seeded_and_searchable(client):
    headers = _register(client)
    questions = client.get("/question-bank?limit=100", headers=headers).json()
    assert len(questions) >= 25
    categories = {q["category"] for q in questions}
    assert {"Technical", "HR", "Behavioral", "Coding"} <= categories

    results = client.get(
        "/question-bank/search",
        params={"q": "Java HashMap collisions buckets"},
        headers=headers,
    ).json()
    assert results
    assert "HashMap" in results[0]["question_text"]
    assert results[0]["similarity"] is not None

    coding = client.get(
        "/question-bank/search",
        params={"q": "array sum problem", "category": "Coding"},
        headers=headers,
    ).json()
    assert coding and all(q["category"] == "Coding" for q in coding)


def test_add_question_duplicate_rejected_and_isolation(client):
    owner, other = _register(client), _register(client)
    payload = {
        "category": "Technical", "topic": "Kafka",
        "question_text": "How does Kafka guarantee message ordering within a partition?",
        "answer_outline": "Single partition consumer reads sequentially; key-based partitioning.",
        "difficulty": "medium", "skill_tags": ["Kafka"],
    }
    created = client.post("/question-bank", headers=owner, json=payload)
    assert created.status_code == 201, created.text
    duplicate = client.post("/question-bank", headers=owner, json=payload)
    assert duplicate.status_code == 409
    # User-added questions are private to their creator.
    other_questions = client.get(
        "/question-bank?limit=200", headers=other
    ).json()
    assert all("Kafka guarantee" not in q["question_text"] for q in other_questions)
    assert client.get("/question-bank/search?q=java").status_code == 401


def test_grounded_generate_mock_returns_retrieved(client):
    headers = _register(client)
    response = client.post(
        "/question-bank/generate", headers=headers,
        json={"role": "Java Developer", "skills": ["Java", "Spring Boot"],
              "difficulty": "medium", "count": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "retrieved"
    assert len(body["questions"]) == 3
    assert body["retrieved"]
    assert all(q["question_text"] for q in body["questions"])
