import pytest
from fastapi.testclient import TestClient

from server.agent.adapters.fake import FakeAdapter
from server.api.app import create_app
from server.voice.transcribe import TranscribeError
from tests.conftest import add_account

CLIP = ("audio", ("voice.mp4", b"\0" * 4096, "audio/mp4"))


@pytest.fixture
def cfg(ctx):  # overrides tests/api/conftest.py: make_client builds from this flagged copy
    return ctx.config.model_copy(update={"flags": {"voice": True}})


class Fixed:
    def __init__(self, text="What did I spend on fuel?", error=None):
        self.text, self.error, self.calls = text, error, 0

    def transcribe(self, audio, mime):
        self.calls += 1
        if self.error:
            raise self.error
        return self.text


def test_route_is_hidden_while_flag_off(cfg):
    off = cfg.model_copy(update={"flags": {}})
    c = TestClient(create_app(off, lambda: FakeAdapter([])), base_url="http://localhost")
    c.cookies.set("ka_session", add_account(off))
    assert c.post("/api/voice/transcribe", files=[CLIP]).status_code == 404


def test_transcript_comes_back_and_silence_is_refused(make_client):
    ok = make_client(transcriber_factory=lambda _c: Fixed())
    assert ok.post("/api/voice/transcribe", files=[CLIP]).json() == {
        "text": "What did I spend on fuel?"
    }
    quiet = make_client(transcriber_factory=lambda _c: Fixed(text="Thank you for watching!"))
    r = quiet.post("/api/voice/transcribe", files=[CLIP])
    assert r.status_code == 422 and r.json()["detail"] == "Didn't catch that."


def test_bad_uploads_and_provider_errors_are_readable(make_client):
    t = Fixed(error=TranscribeError("Voice transcription failed. Try again."))
    c = make_client(transcriber_factory=lambda _c: t)
    assert c.post("/api/voice/transcribe",
                  files=[("audio", ("a.ogg", b"\0" * 4096, "audio/ogg"))]).status_code == 400
    assert c.post("/api/voice/transcribe",
                  files=[("audio", ("a.mp4", b"\0" * 10, "audio/mp4"))]).status_code == 400
    assert t.calls == 0  # refused before any paid call
    r = c.post("/api/voice/transcribe", files=[CLIP])
    assert r.status_code == 502 and r.json()["detail"] == "Voice transcription failed. Try again."


def test_thirty_first_clip_in_ten_minutes_is_refused(make_client):
    c = make_client(transcriber_factory=lambda _c: Fixed())
    codes = [c.post("/api/voice/transcribe", files=[CLIP]).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429


def test_no_credits_is_a_refusal_the_phone_shows_not_a_retry(make_client):
    from server.voice.transcribe import TranscribeRefused

    t = Fixed(error=TranscribeRefused("OpenAI has no credits left for transcription."))
    r = make_client(transcriber_factory=lambda _c: t).post("/api/voice/transcribe", files=[CLIP])
    assert r.status_code == 503
    assert r.json()["detail"] == "OpenAI has no credits left for transcription."
