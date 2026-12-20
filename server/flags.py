"""Feature flags: the one list of known flags and the one way to check them."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from server.config import Config


@dataclass(frozen=True)
class FlagInfo:
    description: str


FLAGS: dict[str, FlagInfo] = {
    "google": FlagInfo("Drive statement inbox and Sheet copy"),
    "tracing": FlagInfo("OpenTelemetry traces to Langfuse"),
    "web_search": FlagInfo("Web search and page reading"),
    "movies": FlagInfo("Movies toolkit (TMDB)"),
    "local_models": FlagInfo("Local model mode: try models running on this machine (experiment)"),
    "open_signup": FlagInfo("Anyone can create an account; off: only the first account"),
    "streaming": FlagInfo("Chat replies stream as the model writes them (F-009)"),
}
# Removed flags get a message that says what happened, not "unknown flag".
REMOVED_FLAGS: dict[str, str] = {
    "private_routing": "removed on 22 Nov with the private model route; delete it from flags",
}


def is_on(cfg: "Config", name: str) -> bool:
    if name not in FLAGS:
        raise KeyError(f"unknown flag: {name}")
    return bool(cfg.flags.get(name, False))

