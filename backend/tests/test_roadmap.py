"""ROADMAP Phase 2 tests: Personalized Learning Roadmap."""

import uuid


def _register(client):
    email = f"learner-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Learner", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_generate_7_and_30_day_roadmaps(client):
    headers = _register(client)
    assert client.get("/roadmap/current", headers=headers).json() is None
    seven = client.post("/roadmap/generate", headers=headers, json={"duration_days": 7})
    assert seven.status_code == 201, seven.text
    body = seven.json()
    assert len(body["tasks"]) == 7
    assert [t["day_number"] for t in body["tasks"]] == list(range(1, 8))
    assert body["completion_percent"] == 0.0
    assert body["source"] == "heuristic"

    thirty = client.post(
        "/roadmap/generate", headers=headers, json={"duration_days": 30}
    ).json()
    assert len(thirty["tasks"]) == 30
    current = client.get(
        "/roadmap/current?duration_days=30", headers=headers
    ).json()
    assert current["id"] == thirty["id"]


def test_roadmap_validation_and_isolation(client):
    owner, other = _register(client), _register(client)
    assert client.post(
        "/roadmap/generate", headers=owner, json={"duration_days": 14}
    ).status_code == 422
    roadmap = client.post(
        "/roadmap/generate", headers=owner, json={"duration_days": 7}
    ).json()
    assert client.get(f"/roadmap/{roadmap['id']}", headers=other).status_code == 404
    task_id = roadmap["tasks"][0]["id"]
    assert client.patch(
        f"/roadmap/tasks/{task_id}", headers=other, json={"completed": True}
    ).status_code == 404
    assert client.get("/roadmap/current").status_code == 401


def test_task_completion_updates_percent(client):
    headers = _register(client)
    roadmap = client.post(
        "/roadmap/generate", headers=headers, json={"duration_days": 7}
    ).json()
    task_id = roadmap["tasks"][0]["id"]
    updated = client.patch(
        f"/roadmap/tasks/{task_id}", headers=headers, json={"completed": True}
    ).json()
    assert updated["tasks"][0]["completed"] is True
    assert updated["completion_percent"] == round(1 / 7 * 100, 1)
    reverted = client.patch(
        f"/roadmap/tasks/{task_id}", headers=headers, json={"completed": False}
    ).json()
    assert reverted["completion_percent"] == 0.0


def test_roadmap_uses_weak_topics_from_interviews(client):
    headers = _register(client)
    session = client.post(
        "/sessions", headers=headers,
        json={"role": "Java Developer", "topics": ["Java"],
              "difficulty": "easy", "num_questions": 1},
    ).json()
    question = session["current_question"]
    client.post(
        f"/sessions/{session['id']}/answer", headers=headers,
        json={"question_id": question["id"], "answer_text": "I don't know."},
    )
    roadmap = client.post(
        "/roadmap/generate", headers=headers, json={"duration_days": 7}
    ).json()
    assert roadmap["based_on_sessions"] >= 1
    assert any(item["topic"] == "Java" for item in roadmap["weak_topics"])
    assert any("Java" in task["title"] or "Java" in task["topic"]
               for task in roadmap["tasks"])
