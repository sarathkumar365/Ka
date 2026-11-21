"""Turn one recorded clip into text with an OpenAI-compatible transcription endpoint."""

import logging
import os
import time
from collections.abc import Mapping
from typing import Protocol

import openai

from server.config import VoiceConfig

log = logging.getLogger(__name__)

# No personal or finance data here: it goes to the transcription provider with every clip.
HINT = "The speaker is talking to Ka, their personal assistant, about their life, work and money."
# The provider reads the format from the file name, so it must match the recorded type.
ACCEPTED = {
    "audio/mp4": "voice.mp4",
    "audio/x-m4a": "voice.m4a",
    "audio/m4a": "voice.m4a",
    "audio/webm": "voice.webm",
    "audio/mpeg": "voice.mp3",
    "audio/wav": "voice.wav",
}


class TranscribeError(Exception):
    """The message is safe to show the person."""


class TranscribeRefused(TranscribeError):
    """Retrying the same clip cannot help (no credits, no key)."""


class Transcriber(Protocol):
    def transcribe(self, audio: bytes, mime: str) -> str: ...


def base_type(mime: str) -> str:
    return mime.split(";", 1)[0].strip().lower()


def file_name_for(mime: str) -> str | None:
    return ACCEPTED.get(base_type(mime))


class OpenAITranscriber:
    def __init__(self, cfg: VoiceConfig, api_key: str, client=None) -> None:
        self.cfg = cfg
        self.client = client or openai.OpenAI(
            base_url=cfg.base_url, api_key=api_key, timeout=30, max_retries=1
        )

    def transcribe(self, audio: bytes, mime: str) -> str:
        name = file_name_for(mime)
        if name is None:
            raise TranscribeError("Unsupported audio type.")
        kwargs: dict = {
            "model": self.cfg.model,
            "file": (name, audio, base_type(mime)),
            "prompt": HINT,
        }
        if self.cfg.language:
            kwargs["language"] = self.cfg.language
        start = time.monotonic()
        try:
            result = self.client.audio.transcriptions.create(**kwargs)
        except openai.RateLimitError as e:
            if getattr(e, "code", None) == "insufficient_quota":
                raise TranscribeRefused("OpenAI has no credits left for transcription.") from e
            raise TranscribeError("Voice transcription failed. Try again.") from e
        except openai.APIError as e:
            raise TranscribeError("Voice transcription failed. Try again.") from e
        log.info("transcribed %d bytes %s in %.1fs", len(audio), name, time.monotonic() - start)
        return result.text


def build_transcriber(cfg: VoiceConfig, env: Mapping[str, str] = os.environ) -> Transcriber:
    key = env.get("OPENAI_API_KEY")
    if not key:
        raise TranscribeRefused("OPENAI_API_KEY not set")
    return OpenAITranscriber(cfg, key)
