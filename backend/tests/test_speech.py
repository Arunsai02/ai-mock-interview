"""ROADMAP Phase 4 tests: Advanced Speech Analysis."""

import uuid

from app import speech


def _register(client):
    email = f"speech-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Speaker", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_speech_metrics_unit():
    transcript = (
        "Um, so basically a HashMap, uh, like stores keys in buckets. "
        "The the hash code decides the bucket, you know. "
        "For example in my project I used it for caching."
    )
    result = speech.analyze_speech(transcript, duration_seconds=30,
                                   pause_count=5, longest_pause_seconds=2.5)
    metrics = result["metrics"]
    assert metrics["filler_total"] >= 4
    assert "um" in metrics["filler_words"]
    assert metrics["words_per_minute"] is not None
    assert metrics["pause_count"] == 5
    assert "the" in metrics["immediate_repeats"]
    assert 1 <= metrics["clarity_score"] <= 10
    assert result["suggestions"]
    assert result["source"] == "heuristic"


def test_speech_pace_classification():
    fast = speech.analyze_speech(" ".join(["word"] * 200), duration_seconds=60)
    assert fast["metrics"]["pace"] == "fast"
    good = speech.analyze_speech(" ".join(["word"] * 140), duration_seconds=60)
    assert good["metrics"]["pace"] == "good"
    no_duration = speech.analyze_speech("Hello there, this is an answer.")
    assert no_duration["metrics"]["words_per_minute"] is None


def test_speech_endpoint_and_isolation(client):
    owner, other = _register(client), _register(client)
    response = client.post(
        "/speech/analyze", headers=owner,
        json={"transcript": "Um, first, a closure remembers variables. "
                            "For example a counter factory. In summary it helps.",
              "duration_seconds": 20, "pause_count": 1,
              "longest_pause_seconds": 1.0},
    )
    assert response.status_code == 201, response.text
    assert response.json()["metrics"]["clarity_score"] >= 4
    assert len(client.get("/speech", headers=owner).json()) == 1
    assert client.get("/speech", headers=other).json() == []
    assert client.post("/speech/analyze", json={"transcript": "hi"}).status_code == 401
    assert client.post(
        "/speech/analyze", headers=owner,
        json={"transcript": "hi", "session_id": 999999},
    ).status_code == 404
