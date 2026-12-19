"""Which model each job calls, decided once when ka serve boots (config model_mode)."""

import logging
import os
import threading
from collections.abc import Callable, Mapping

from server.agent.core import Adapter
from server.config import JOB_CATEGORY, Config, ConfigError, ModelChoice, ModelConfig, ModelMode
from server.integrations.openrouter_catalog import Capabilities

from .adapters import FallbackAdapter, build_adapter
from .local_detect import LocalServer, detect_local

log = logging.getLogger(__name__)

NO_SERVER = "no local model server found; start one or set models.local"
SERVE_JOBS = tuple(job for job in JOB_CATEGORY if job != "eval_judge")  # the judge stays vendor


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


Lookup = Callable[[str], Capabilities | None]


def _chosen(model: ModelConfig, choice: ModelChoice | None) -> ModelConfig:
    """The chat model with the chat's choice applied. A chosen model with no effort thinks at
    its own default, not at the configured model's; it is never its own fallback."""
    if choice is None:
        return model
    chosen = choice.model or model.model
    if choice.effort is not None:
        effort = choice.effort
    else:
        effort = model.reasoning if chosen == model.model else None
    fallbacks = [f for f in model.fallbacks if f != chosen]
    return model.model_copy(update={"model": chosen, "reasoning": effort, "fallbacks": fallbacks})


def adapter_for(
    cfg: Config,
    job: str,
    env: Mapping[str, str] = os.environ,
    capabilities: Lookup = lambda _id: None,
    choice: ModelChoice | None = None,
) -> Adapter:
    """The model for one job. Without a booted status (every CLI command) it is the vendor one.
    `choice` (a chat's picker choice) applies only on the vendor route: local modes ignore it."""
    status: RoutingStatus | None = cfg._routing
    if status and status.mode == "local_only":
        return build_adapter(status.local, env)
    if status is None or status.mode == "vendor" or status.local is None:
        vendor = _chosen(cfg.model_for(JOB_CATEGORY[job]), choice)
        return build_adapter(vendor, env, capabilities=capabilities)
    vendor = build_adapter(cfg.model_for(JOB_CATEGORY[job]), env, capabilities=capabilities)
    local = build_adapter(status.local, env, max_tries=1)  # a dead server falls back fast
    return FallbackAdapter(local, vendor, lambda reason: status.record_fallback(job, reason))


def build_job_factories(
    cfg: Config,
    mode: ModelMode,
    port: int,
    detect: Callable[..., list[LocalServer]] = detect_local,
    env: Mapping[str, str] = os.environ,
    capabilities: Lookup = lambda _id: None,
) -> tuple[dict[str, Callable[..., Adapter]], RoutingStatus, Config]:
    """One adapter factory per job, the status for Settings, and a Config that carries it.
    Each factory takes an optional `choice` (only the chat passes one)."""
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
    factories = {
        job: (lambda choice=None, job=job: adapter_for(booted, job, env, capabilities, choice))
        for job in SERVE_JOBS
    }
    for factory in factories.values():
        factory()  # fail now, not on the first message, if a key is missing
    return factories, status, booted
