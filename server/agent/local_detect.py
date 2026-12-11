"""Find model servers running on this machine. All three speak the OpenAI chat API."""

from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

PROBES: tuple[tuple[str, str], ...] = (
    ("ollama", "http://localhost:11434/v1"),
    ("lmstudio", "http://localhost:1234/v1"),
    ("llamacpp", "http://localhost:8080/v1"),
)


@dataclass(frozen=True)
class LocalServer:
    name: str
    base_url: str
    models: tuple[str, ...]


def _get(url: str) -> httpx.Response:
    # trust_env off: a proxy variable must not send a localhost probe elsewhere
    return httpx.get(url, timeout=0.5, trust_env=False)


def probe(
    base_url: str, name: str = "local", get: Callable[[str], httpx.Response] | None = None
) -> LocalServer | None:
    """The server at base_url, or None when nothing there lists at least one model."""
    try:
        resp = (get or _get)(f"{base_url.rstrip('/')}/models")
        if resp.status_code != 200:
            return None
        models = tuple(m["id"] for m in resp.json()["data"] if isinstance(m["id"], str))
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None  # down, or something else is listening on that port
    return LocalServer(name, base_url, models) if models else None


def detect_local(
    skip_port: int | None = None, get: Callable[[str], httpx.Response] | None = None
) -> list[LocalServer]:
    found = (
        probe(url, name, get) for name, url in PROBES if urlsplit(url).port != skip_port
    )
    return [server for server in found if server]
