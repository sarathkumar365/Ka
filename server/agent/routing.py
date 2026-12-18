"""Which model each job calls, decided once when ka serve boots (config model_mode)."""

import logging
import os
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from server.config import JOB_CATEGORY, Config, ConfigError, ModelConfig, ModelMode

from .adapters import Adapter, FallbackAdapter, build_adapter
from .local_detect import LocalServer, detect_local

log = logging.getLogger(__name__)

NO_SERVER = "no local model server found; start one or set models.local"
SERVE_JOBS = tuple(job for job in JOB_CATEGORY if job != "eval_judge")  # the judge stays vendor


@dataclass(frozen=True)
class ModelChoice:
    """What the owner picked for one chat; None means the configured default."""

    model: str | None
    effort: str | None


class RoutingStatus:
    """What was decided at boot, plus fallbacks since then. Shown read-only in Settings."""

    def __init__(
        self, mode: ModelMode, local: ModelConfig | None, detected: list[LocalServer]
    ) -> None:
        self.mode, self.local, self.detected = mode, local, detected
        self._fallbacks: dict[str, dict] = {}
        self._lock = threading.Lock()

    def record_fallback(self, job: str, reason: str) -> None:
        log.info("job %s fell back to the vendor model: %s", job, reason)
        with self._lock:
            count = self._fallbacks.get(job, {}).get("count", 0)
            self._fallbacks[job] = {"count": count + 1, "last_reason": reason}

    def as_dict(self) -> dict:
        with self._lock:
            fallbacks = {job: dict(entry) for job, entry in self._fallbacks.items()}
        local = self.local and {"model": self.local.model, "base_url": _url(self.local)}
        return {
            "mode": self.mode,
            "local": local,
            "detected": [
                {"name": s.name, "base_url": s.base_url, "models": list(s.models)}
                for s in self.detected
            ],
            "fallbacks": fallbacks,
        }


def _url(local: ModelConfig) -> str:
    return local.base_url or "http://localhost:11434/v1"


def _first_chat_model(detected: list[LocalServer]) -> ModelConfig | None:
    for server in detected:
        for model in server.models:
            if "embed" not in model.lower():  # servers list embedding models too; they cannot chat
                return ModelConfig(provider="ollama", model=model, base_url=server.base_url)
    return None


def adapter_for(cfg: Config, job: str, env: Mapping[str, str] = os.environ) -> Adapter:
    """The model for one job. Without a booted status (every CLI command) it is the vendor one."""
    status: RoutingStatus | None = cfg._routing
    if status and status.mode == "local_only":
        return build_adapter(status.local, env)
    vendor = lambda: build_adapter(cfg.model_for(JOB_CATEGORY[job]), env)
    if status is None or status.mode == "vendor" or status.local is None:
        return vendor()
    local = build_adapter(status.local, env, max_tries=1)  # a dead server falls back fast
    return FallbackAdapter(local, vendor(), lambda reason: status.record_fallback(job, reason))


def build_job_factories(
    cfg: Config,
    mode: ModelMode,
    port: int,
    detect: Callable[..., list[LocalServer]] = detect_local,
    env: Mapping[str, str] = os.environ,
) -> tuple[dict[str, Callable[[], Adapter]], RoutingStatus, Config]:
    """One adapter factory per job, the status for Settings, and a Config that carries it."""
    local, detected = None, []
    if mode != "vendor":
        local = cfg.models.get("local")
        if local and local.provider != "ollama":
            raise ConfigError(
                "models.local must use provider ollama (any OpenAI-compatible local server: "
                "set base_url)"
            )
        detected = detect(skip_port=port)
        local = local or _first_chat_model(detected)
        if local is None:
            if mode == "local_only":
                raise ConfigError(NO_SERVER)
            log.warning("%s: using vendor models", NO_SERVER)
    status = RoutingStatus(mode, local, detected)
    booted = cfg.model_copy()
    booted._routing = status  # user_config copies keep it, so tools see the same route
    factories = {job: (lambda job=job: adapter_for(booted, job, env)) for job in SERVE_JOBS}
    for factory in factories.values():
        factory()  # fail now, not on the first message, if a key is missing
    return factories, status, booted
