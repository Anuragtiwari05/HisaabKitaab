# test_speech.py
# Tests for voice notes: the audio checks, Sarvam first with Gemini as the
# fallback, the Sarvam request format, and the /api/voice endpoint.
# No internet is used: the providers and the graph are replaced by fakes.

import json

import pytest
import requests
from fastapi.testclient import TestClient

from app import api, speech
from app.speech import AudioRejected, SpeechError

AUDIO = b"x" * 5000  # pretend audio, big enough to pass the "too short" check


# ---------- the checks on the upload ----------
@pytest.mark.parametrize("content_type", ["audio/webm", "audio/webm;codecs=opus", "audio/mp4", "audio/wav", "video/webm"])
def test_audio_types_are_accepted(content_type: str) -> None:
    speech.validate_audio(content_type, 5000)


@pytest.mark.parametrize(
    ("content_type", "size", "status"),
    [("text/plain", 5000, 415), (None, 5000, 415), ("audio/webm", speech.MAX_AUDIO_BYTES + 1, 413), ("audio/webm", 100, 400)],
)
def test_bad_uploads_are_rejected(content_type: str | None, size: int, status: int) -> None:
    with pytest.raises(AudioRejected) as error:
        speech.validate_audio(content_type, size)
    assert error.value.status == status


# ---------- Sarvam first, Gemini as the fallback ----------
@pytest.fixture
def providers(monkeypatch):
    """Replaces both providers with fakes that record how they were called."""
    calls: list[str] = []
    behaviour = {"sarvam": lambda: "sarvam text", "gemini": lambda: "gemini text"}

    def fake_sarvam(audio: bytes, mime: str) -> str:
        calls.append("sarvam")
        return behaviour["sarvam"]()

    def fake_gemini(audio: bytes, mime: str) -> str:
        calls.append("gemini")
        return behaviour["gemini"]()

    monkeypatch.setattr(speech, "_transcribe_sarvam", fake_sarvam)
    monkeypatch.setattr(speech, "_transcribe_gemini", fake_gemini)
    monkeypatch.setattr(speech, "SARVAM_API_KEY", "test-sarvam-key")
    return calls, behaviour


def test_sarvam_is_used_when_it_works(providers) -> None:
    calls, _ = providers
    result = speech.transcribe(AUDIO, "audio/webm")
    assert (result.provider, result.text) == ("sarvam", "sarvam text")
    assert calls == ["sarvam"]


def test_gemini_is_used_when_sarvam_fails(providers) -> None:
    calls, behaviour = providers

    def failing() -> str:
        raise requests.Timeout("too slow")

    behaviour["sarvam"] = failing
    result = speech.transcribe(AUDIO, "audio/webm")
    assert (result.provider, result.text) == ("gemini", "gemini text")
    assert calls == ["sarvam", "gemini"]


def test_gemini_is_used_when_there_is_no_sarvam_key(providers, monkeypatch) -> None:
    calls, _ = providers
    monkeypatch.setattr(speech, "SARVAM_API_KEY", None)
    assert speech.transcribe(AUDIO, "audio/webm").provider == "gemini"
    assert calls == ["gemini"]


def test_silence_from_sarvam_is_reported_without_asking_gemini(providers) -> None:
    calls, behaviour = providers
    behaviour["sarvam"] = lambda: ""
    with pytest.raises(SpeechError) as error:
        speech.transcribe(AUDIO, "audio/webm")
    assert error.value.code == "no_speech" and calls == ["sarvam"]


def test_both_providers_failing_gives_one_clear_error(providers) -> None:
    _, behaviour = providers

    def failing() -> str:
        raise RuntimeError("down")

    behaviour["sarvam"] = failing
    behaviour["gemini"] = failing
    with pytest.raises(SpeechError) as error:
        speech.transcribe(AUDIO, "audio/webm")
    assert error.value.code == "unavailable"


def test_gemini_silence_is_no_speech(providers, monkeypatch) -> None:
    _, behaviour = providers
    monkeypatch.setattr(speech, "SARVAM_API_KEY", None)
    behaviour["gemini"] = lambda: ""
    with pytest.raises(SpeechError) as error:
        speech.transcribe(AUDIO, "audio/webm")
    assert error.value.code == "no_speech"


# ---------- what is sent to Sarvam ----------
def test_sarvam_request_follows_the_documented_format(monkeypatch) -> None:
    seen: dict = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"transcript": " mera naam Sharma hai "}

    def fake_post(url: str, **kwargs) -> FakeResponse:
        seen.update(url=url, **kwargs)
        return FakeResponse()

    monkeypatch.setattr(speech, "SARVAM_API_KEY", "secret-test-key")
    monkeypatch.setattr(speech.requests, "post", fake_post)
    assert speech._transcribe_sarvam(AUDIO, "audio/webm") == "mera naam Sharma hai"
    assert seen["url"] == "https://api.sarvam.ai/speech-to-text"
    assert seen["headers"] == {"api-subscription-key": "secret-test-key"}
    assert seen["data"]["model"] == "saaras:v3" and seen["data"]["mode"] == "translit"
    assert seen["files"]["file"][1] == AUDIO and seen["files"]["file"][2] == "audio/webm"
    assert seen["timeout"] == speech.SARVAM_TIMEOUT_SECONDS


# ---------- the endpoint ----------
def post_voice(client: TestClient, content: bytes = AUDIO, content_type: str = "audio/webm"):
    """Uploads a pretend voice note the way the website does."""
    return client.post(
        "/api/voice", files={"audio": ("note.webm", content, content_type)}, data={"thread_id": "t1", "language": "en"}
    )


def test_voice_endpoint_sends_the_transcript_then_the_reply(monkeypatch, admin_client) -> None:
    sent_to_graph: list = []

    def fake_chat(shop_id: int, message: str, thread_id: str, language: str) -> dict:
        sent_to_graph.append((shop_id, message, thread_id, language))
        return {"reply": "Saved", "approval": None, "sent_results": []}

    monkeypatch.setattr(api, "transcribe", lambda audio, content_type: speech.Transcript("Sharma ji ne 100 diye", "gemini"))
    monkeypatch.setattr(api.service, "chat", fake_chat)
    response = post_voice(admin_client)
    events = [json.loads(line) for line in response.text.splitlines()]
    assert response.status_code == 200
    assert events[0] == {"event": "transcript", "transcript": "Sharma ji ne 100 diye", "provider": "gemini"}
    assert events[1]["event"] == "result" and events[1]["reply"] == "Saved" and events[1]["provider"] == "gemini"
    assert sent_to_graph == [(7, "Sharma ji ne 100 diye", "t1", "en")]  # the SAME graph and thread as /api/chat


def test_voice_endpoint_reports_a_graph_failure_after_the_transcript(monkeypatch, admin_client) -> None:
    def broken_chat(shop_id: int, message: str, thread_id: str, language: str) -> dict:
        raise RuntimeError("boom")

    monkeypatch.setattr(api, "transcribe", lambda audio, content_type: speech.Transcript("hello", "sarvam"))
    monkeypatch.setattr(api.service, "chat", broken_chat)
    events = [json.loads(line) for line in post_voice(admin_client).text.splitlines()]
    assert [event["event"] for event in events] == ["transcript", "error"] and events[1]["code"] == "server"


def test_voice_endpoint_error_statuses(monkeypatch, admin_client) -> None:
    client = admin_client
    assert post_voice(client, content_type="text/plain").status_code == 415
    assert post_voice(client, content=b"tiny").status_code == 400
    assert post_voice(client, content=b"x" * (speech.MAX_AUDIO_BYTES + 10)).status_code == 413

    def raise_for(code: str):
        def fake(audio: bytes, content_type: str):
            raise SpeechError(code)

        return fake

    for code, status in [("no_speech", 422), ("busy", 429), ("unavailable", 503)]:
        monkeypatch.setattr(api, "transcribe", raise_for(code))
        response = post_voice(client)
        assert response.status_code == status and response.json()["detail"] == code
