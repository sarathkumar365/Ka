import httpx
import openai

from server.config import VoiceConfig
from server.voice.clean import clean_transcript
from server.voice.transcribe import (
    OpenAITranscriber,
    TranscribeError,
    build_transcriber,
    file_name_for,
)


def test_silence_phrases_and_empty_text_are_dropped():
    for text in [
        "",
        "  ",
        "...",
        "Thank you.",
        "thanks for watching!",
        "Thank you for watching",
        "Please subscribe.",
        " you ",
    ]:
        assert clean_transcript(text) is None, text
    assert clean_transcript("  How much did I spend on food?  ") == "How much did I spend on food?"
    assert clean_transcript("Thank you, now add milk to my list.") == (
        "Thank you, now add milk to my list."
    )


def test_file_name_follows_recorded_type():
    assert file_name_for("audio/mp4;codecs=mp4a.40.2") == "voice.mp4"
    assert file_name_for("audio/webm;codecs=opus") == "voice.webm"
    assert file_name_for("AUDIO/X-M4A") == "voice.m4a"
    assert file_name_for("audio/ogg;codecs=opus") is None
    assert file_name_for("text/plain") is None


class FakeClient:
    def __init__(self, result=None, error=None):
        self.calls, self.result, self.error = [], result, error
        self.audio = self
        self.transcriptions = self

    def create(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        return self.result


def test_openai_transcriber_sends_named_file_and_model_but_no_prompt():
    client = FakeClient(result=type("R", (), {"text": " Hello Ka "})())
    t = OpenAITranscriber(VoiceConfig(language="en"), "k", client=client)
    assert t.transcribe(b"x" * 2000, "audio/mp4") == " Hello Ka "
    call = client.calls[0]
    assert call["model"] == "gpt-4o-mini-transcribe"
    assert call["file"][0] == "voice.mp4" and call["file"][2] == "audio/mp4"
    # a prompt comes back as the transcript of short or quiet clips ("hi" became the hint)
    assert "prompt" not in call and call["language"] == "en"


def test_provider_error_becomes_readable_transcribe_error():
    err = openai.APIConnectionError(request=httpx.Request("POST", "https://x"))
    t = OpenAITranscriber(VoiceConfig(), "k", client=FakeClient(error=err))
    try:
        t.transcribe(b"x" * 2000, "audio/webm")
    except TranscribeError as e:
        assert "transcription" in str(e).lower()
    else:
        raise AssertionError("expected TranscribeError")


def test_no_credits_raises_a_refusal():
    from server.voice.transcribe import TranscribeRefused

    err = openai.RateLimitError(
        "quota",
        response=httpx.Response(429, request=httpx.Request("POST", "https://x")),
        body={"code": "insufficient_quota"},  # the SDK passes the inner error object
    )
    t = OpenAITranscriber(VoiceConfig(), "k", client=FakeClient(error=err))
    try:
        t.transcribe(b"x" * 2000, "audio/mp4")
    except TranscribeRefused as e:
        assert "credits" in str(e)
    else:
        raise AssertionError("expected TranscribeRefused")


def test_local_whisper_needs_no_openai_key():
    local = VoiceConfig(base_url="http://127.0.0.1:9000/v1")
    assert isinstance(build_transcriber(local, env={}), OpenAITranscriber)


def test_missing_key_refusal_is_user_copy():
    import pytest

    from server.voice.transcribe import TranscribeRefused

    with pytest.raises(TranscribeRefused, match="isn't set up"):
        build_transcriber(VoiceConfig(), env={})
