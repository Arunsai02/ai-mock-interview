"""TODO step 5 tests: POST /transcribe voice transcription.

No real API key: httpx.post is monkeypatched with realistic OpenAI /
Gemini response shapes, same as the LLM tests.
"""

import base64
import uuid

import pytest

from app import llm
from app.config import settings
from app.routers.transcribe import MAX_AUDIO_BYTES

AUDIO = b"fake-audio-bytes"


def _register(client):
    email = f"voice-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Voice User", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _upload(client, headers=None, filename="answer.webm",
            content_type="audio/webm;codecs=opus", content=AUDIO):
    return client.post(
        "/transcribe",
        headers=headers or {},
        files={"file": (filename, content, content_type)},
    )


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


@pytest.fixture
def mock_mode(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "mock")
    monkeypatch.setattr(settings, "llm_api_key", "")


def test_transcribe_requires_auth(client, mock_mode):
    assert _upload(client).status_code == 401


def test_transcribe_mock_mode_returns_clear_503(client, mock_mode):
    response = _upload(client, _register(client))
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "API key" in detail
    assert "Typing" in detail  # fallback stays obvious to the user


def test_transcribe_rejects_invalid_type(client, mock_mode):
    headers = _register(client)
    response = _upload(
        client, headers, filename="notes.txt", content_type="text/plain"
    )
    assert response.status_code == 400
    assert "Unsupported audio format" in response.json()["detail"]


def test_transcribe_rejects_oversize_audio(client, mock_mode):
    headers = _register(client)
    response = _upload(client, headers, content=b"x" * (MAX_AUDIO_BYTES + 1))
    assert response.status_code == 413


def test_transcribe_openai_success(client, monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "transcribe_model", "")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _FakeResponse({"text": "HashMap uses buckets and equals."})

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    response = _upload(client, _register(client))
    assert response.status_code == 200, response.text
    assert response.json() == {"text": "HashMap uses buckets and equals."}
    url, kwargs = calls[0]
    assert url == "https://api.openai.com/v1/audio/transcriptions"
    assert kwargs["data"] == {"model": "whisper-1"}  # default model
    filename, content, mime = kwargs["files"]["file"]
    assert filename == "answer.webm"
    assert content == AUDIO
    assert mime == "audio/webm"  # codecs parameter stripped


def test_transcribe_gemini_success(client, monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "llm_model", "gemini-test-model")
    monkeypatch.setattr(settings, "transcribe_model", "")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _FakeResponse(
            {"candidates": [{"content": {"parts": [
                {"text": "An interface is a contract."}]}}]}
        )

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    response = _upload(
        client, _register(client),
        filename="answer.m4a", content_type="audio/mp4",
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"text": "An interface is a contract."}
    url, kwargs = calls[0]
    assert "gemini-test-model:generateContent" in url
    parts = kwargs["json"]["contents"][0]["parts"]
    inline = parts[1]["inline_data"]
    assert inline["mime_type"] == "audio/mp4"  # m4a canonicalised
    assert base64.b64decode(inline["data"]) == AUDIO


def test_transcribe_provider_failure_is_clear_error(client, monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")

    def failing_post(url, **kwargs):
        return _FakeResponse({"error": "nope"}, status_code=500)

    monkeypatch.setattr(llm.httpx, "post", failing_post)
    response = _upload(client, _register(client))
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "Transcription failed" in detail
    assert "Traceback" not in detail and "500" not in detail
