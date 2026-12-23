"""ROADMAP Phase 1 tests: Coding Interview Mode.

Judge0 and LLM HTTP are mocked — no real execution service or API key.
"""

import json
import uuid

import pytest

from app import coding, llm
from app.config import settings


def _register(client):
    email = f"coder-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Coder", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create(client, headers, **overrides):
    payload = {
        "role": "Java Developer",
        "skills": ["Arrays", "Hash Map"],
        "language": "java",
        "difficulty": "easy",
    }
    payload.update(overrides)
    return client.post("/coding/sessions", headers=headers, json=payload)


def _fake_result(stdout="", status="Accepted", compile_output=""):
    return {
        "stdout": stdout, "stderr": "", "compile_output": compile_output,
        "status": status, "time_seconds": 0.01, "memory_kb": 1024,
    }


def test_create_coding_session_mock_bank(client):
    headers = _register(client)
    response = _create(client, headers)
    assert response.status_code == 201, response.text
    body = response.json()
    question = body["question"]
    assert question["title"]
    assert question["source"] == "mock"
    assert set(question["starter_code"]) == {"java", "python", "javascript", "cpp"}
    assert len(question["test_cases"]) >= 3
    assert question["total_hints"] >= 3
    assert body["revealed_hints"] == []
    assert body["status"] == "in_progress"


def test_coding_requires_auth_and_validates(client):
    assert client.post("/coding/sessions", json={}).status_code == 401
    headers = _register(client)
    assert _create(client, headers, language="rust").status_code == 422
    assert _create(client, headers, difficulty="extreme").status_code == 422
    session_id = _create(client, headers).json()["id"]
    too_big = client.post(
        f"/coding/sessions/{session_id}/run", headers=headers,
        json={"code": "x" * 50001},
    )
    assert too_big.status_code == 422
    too_much_input = client.post(
        f"/coding/sessions/{session_id}/run", headers=headers,
        json={"code": "print(1)", "custom_input": "y" * 10001},
    )
    assert too_much_input.status_code == 422


def test_coding_ownership_isolation(client):
    owner, other = _register(client), _register(client)
    session_id = _create(client, owner).json()["id"]
    assert client.get(f"/coding/sessions/{session_id}", headers=other).status_code == 404
    assert client.post(f"/coding/sessions/{session_id}/hint", headers=other).status_code == 404
    assert client.get("/coding/sessions", headers=other).json() == []


def test_hints_reveal_progressively_and_track(client):
    headers = _register(client)
    session = _create(client, headers).json()
    first = client.post(f"/coding/sessions/{session['id']}/hint", headers=headers).json()
    assert first["hint"] and first["hints_revealed"] == 1 and first["has_more"]
    detail = client.get(f"/coding/sessions/{session['id']}", headers=headers).json()
    assert detail["revealed_hints"] == [first["hint"]]
    for _ in range(first["total_hints"]):
        last = client.post(f"/coding/sessions/{session['id']}/hint", headers=headers).json()
    assert last["hint"] is None and last["has_more"] is False


def test_run_and_submit_with_mocked_judge0(client, monkeypatch):
    headers = _register(client)
    session = _create(client, headers).json()
    test_cases = session["question"]["test_cases"]
    expected_by_stdin = {t["stdin"]: t["expected_stdout"] for t in test_cases}

    def fake_execute(language, code, stdin):
        assert language == "python"
        return _fake_result(stdout=expected_by_stdin.get(stdin, "custom-out") + "\n")

    monkeypatch.setattr(coding, "execute_code", fake_execute)
    run = client.post(
        f"/coding/sessions/{session['id']}/run", headers=headers,
        json={"code": "print('hi')", "language": "python", "custom_input": "abc"},
    )
    assert run.status_code == 200, run.text
    assert run.json()["kind"] == "run"
    assert run.json()["results"][0]["time_seconds"] == 0.01

    submit = client.post(
        f"/coding/sessions/{session['id']}/submit", headers=headers,
        json={"code": "# solve\nprint(sum(map(int, input().split())))", "language": "python"},
    )
    assert submit.status_code == 200, submit.text
    body = submit.json()
    assert body["passed_count"] == body["total_count"] == len(test_cases)
    assert all(r["passed"] for r in body["results"])
    assert body["feedback"]["source"] == "heuristic"
    assert body["feedback"]["correctness"] == 10.0

    detail = client.get(f"/coding/sessions/{session['id']}", headers=headers).json()
    assert detail["status"] == "completed"
    assert detail["attempt_count"] == 2
    attempts = client.get("/coding/attempts", headers=headers).json()
    assert len(attempts) == 2
    one = client.get(f"/coding/attempts/{attempts[0]['id']}", headers=headers)
    assert one.status_code == 200


def test_submit_partial_pass_feedback(client, monkeypatch):
    headers = _register(client)
    session = _create(client, headers, difficulty="medium").json()
    monkeypatch.setattr(
        coding, "execute_code",
        lambda language, code, stdin: _fake_result(stdout="wrong"),
    )
    submit = client.post(
        f"/coding/sessions/{session['id']}/submit", headers=headers,
        json={"code": "print('wrong')"},
    ).json()
    assert submit["passed_count"] == 0
    assert submit["feedback"]["gaps"]
    detail = client.get(f"/coding/sessions/{session['id']}", headers=headers).json()
    assert detail["status"] == "in_progress"
    assert detail["best_passed"] == 0


def test_judge0_unavailable_is_honest_503(client, monkeypatch):
    headers = _register(client)
    session = _create(client, headers).json()

    def unavailable(language, code, stdin):
        raise coding.Judge0Unavailable("Judge0 not configured for test")

    monkeypatch.setattr(coding, "execute_code", unavailable)
    run = client.post(
        f"/coding/sessions/{session['id']}/run", headers=headers,
        json={"code": "print(1)"},
    )
    assert run.status_code == 503
    assert "Judge0" in run.json()["detail"]
    # No fake attempt was saved.
    assert client.get("/coding/attempts", headers=headers).json() == []


def test_judge0_client_request_shape(monkeypatch):
    monkeypatch.setattr(settings, "judge0_base_url", "https://judge0-ce.p.rapidapi.com")
    monkeypatch.setattr(settings, "judge0_api_key", "test-key")
    monkeypatch.setattr(settings, "judge0_api_host", "")
    calls = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "stdout": "15\n", "stderr": None, "compile_output": None,
                "status": {"id": 3, "description": "Accepted"},
                "time": "0.02", "memory": 2048,
            }

    def fake_post(url, **kwargs):
        calls["url"], calls["kwargs"] = url, kwargs
        return FakeResponse()

    monkeypatch.setattr(coding.httpx, "post", fake_post)
    result = coding.execute_code("java", "class Main {}", "5\n1 2 3 4 5")
    assert result["stdout"] == "15\n"
    assert result["time_seconds"] == 0.02 and result["memory_kb"] == 2048
    assert calls["kwargs"]["json"]["language_id"] == 62
    assert calls["kwargs"]["headers"]["X-RapidAPI-Key"] == "test-key"
    assert calls["kwargs"]["headers"]["X-RapidAPI-Host"] == "judge0-ce.p.rapidapi.com"


def test_judge0_unconfigured_raises(monkeypatch):
    monkeypatch.setattr(settings, "judge0_base_url", "")
    with pytest.raises(coding.Judge0Unavailable):
        coding.execute_code("python", "print(1)", "")


def test_mock_bank_covers_difficulties_and_languages():
    for difficulty in ("easy", "medium", "hard"):
        assert len(coding.MOCK_BANK[difficulty]) >= 3
        for problem in coding.MOCK_BANK[difficulty]:
            assert set(problem.starter_code) == set(coding.LANGUAGES)
            assert len(problem.test_cases) >= 3
            assert len(problem.hints) >= 3
    assert coding.outputs_match("15\n", "15")
    assert not coding.outputs_match("16", "15")


def test_llm_coding_question_generation_mocked(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    payload = {
        "title": "Count Pairs", "topic": "Hash Map",
        "description": "Read n then n ints, print pair count.",
        "examples": [{"input": "3\n1 1 2", "output": "1", "explanation": ""}],
        "constraints": ["n <= 10^5"],
        "starter_code": {"python": "print(0)"},
        "test_cases": [
            {"stdin": "3\n1 1 2", "expected_stdout": "1"},
            {"stdin": "2\n1 2", "expected_stdout": "0"},
        ],
        "hints": ["Count frequencies."],
        "expected_time_complexity": "O(n)",
        "expected_space_complexity": "O(n)",
    }

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(payload)}}]}

    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: FakeResponse())
    question, source = coding.generate_coding_question(
        "Backend Developer", ["Hash Map"], "python", "medium"
    )
    assert source == "llm" and question.title == "Count Pairs"
    # Missing starter languages were filled from templates.
    assert set(question.starter_code) == set(coding.LANGUAGES)


def test_coding_daily_limit(client, monkeypatch):
    headers = _register(client)
    monkeypatch.setattr(settings, "coding_daily_session_limit", 1)
    assert _create(client, headers).status_code == 201
    assert _create(client, headers).status_code == 429
