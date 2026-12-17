"""Feature flags: the one list of known flags and the one way to check them."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

if TYPE_CHECKING:
    from server.config import Config


@dataclass(frozen=True)
class FlagInfo:
    description: str


FLAGS: dict[str, FlagInfo] = {
    "nightly_extraction": FlagInfo("Nightly memory extraction from the day's chats"),
    "web_ui": FlagInfo("Web app served by ka serve"),
    "intake": FlagInfo("Onboarding intake of resumes and memory exports"),
    "category_suggestions": FlagInfo("Model-suggested categories for new merchants"),
    "google": FlagInfo("Drive statement inbox and Sheet copy"),
    "tracing": FlagInfo("OpenTelemetry traces to Langfuse"),
    "web_search": FlagInfo("Web search and page reading"),
    "movies": FlagInfo("Movies toolkit (TMDB)"),
    "loops": FlagInfo("Scheduled tasks that run on their own"),
    "voice": FlagInfo("Mic button in chat: speak a message to Ka"),
    "voice_wave": FlagInfo("Live sound wave while dictating (needs voice)"),
    "feedback": FlagInfo("Thumbs up and down on Ka replies, sent to Langfuse as scores"),
    "local_models": FlagInfo("Local model mode: try models running on this machine (experiment)"),
    "open_signup": FlagInfo("Anyone can create an account; off: only the first account"),
    "attachments": FlagInfo("Images and files in chat"),
}
# Removed flags get a message that says what happened, not "unknown flag".
REMOVED_FLAGS: dict[str, str] = {
    "private_routing": "removed on 22 Nov with the private model route; delete it from flags",
}


def is_on(cfg: "Config", name: str) -> bool:
    if name not in FLAGS:
        raise KeyError(f"unknown flag: {name}")
    return bool(cfg.flags.get(name, False))


def require_flag(name: str):
    """FastAPI dependency: the route does not exist while its flag is off."""

    def check(request: Request) -> None:
        if not is_on(request.app.state.cfg, name):
            raise HTTPException(404, "not found")

    return check
