"""What each configured OpenRouter model can do, read from OpenRouter's public model records.

Raw records are kept on disk so a restart without network still has them; capabilities are derived
on read, so later features can use fields v1 ignores.
"""

import json
import logging
import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import get_args

import httpx

from server.config import Config, Effort

log = logging.getLogger(__name__)

EFFORT_WORDS = frozenset(get_args(Effort))

BASE = "https://openrouter.ai/api/v1"
TIMEOUT = 20.0
MAX_AGE = timedelta(hours=24)


def http_get_json(url: str) -> dict | None:
    """Parsed JSON body, or None on 404. Raises on network errors and other bad statuses."""
    r = httpx.get(url, timeout=TIMEOUT)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


@dataclass(frozen=True)
class Capabilities:
    id: str
    name: str
    vision: bool
    tools: bool
    efforts: tuple[str, ...]
    default_effort: str | None
    can_turn_off: bool
    zdr_ok: bool
    max_completion_tokens: int | None
    canonical_slug: str | None = None  # the dated name a provider may answer under


def configured_openrouter_ids(cfg: Config) -> list[str]:
    """Every OpenRouter model named in config: each category's model, fallbacks and choices, in order."""
    ids: list[str] = []
    for m in cfg.models.values():
        if m.provider == "openrouter":
            ids += [m.model, *m.fallbacks, *m.choices]
    return list(dict.fromkeys(ids))


class Catalog:
    def __init__(self, path: Path, fetch: Callable[[str], dict | None] = http_get_json):
        self.path = path
        self.fetch = fetch
        self.fetched_at: datetime | None = None
        self.models: dict[str, dict] = {}
        self.zdr: dict[str, list[dict]] = {}
        self.asked: set[str] = set()  # ids the last refresh asked for, found or not

    def load(self) -> None:
        """Read the file; a missing, corrupt or partial one leaves the catalogue empty."""
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text())
            fetched_at = datetime.fromisoformat(data["fetched_at"])
            models, zdr = data["models"], data["zdr"]
            asked = set(data.get("asked") or models)  # older copies did not record it
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("OpenRouter catalogue file unreadable, starting empty: %s", e)
            return
        self.fetched_at, self.models, self.zdr, self.asked = fetched_at, models, zdr, asked

    def is_stale(self, now: datetime, model_ids: Iterable[str] = ()) -> bool:
        """Over a day old, or missing an id the config names that the last refresh never asked
        for: a model added to config is fetched at the next start, not a day later. An id
        OpenRouter does not know was asked, so it does not force a fetch every hour."""
        if self.fetched_at is None or now - self.fetched_at > MAX_AGE:
            return True
        return not set(model_ids) <= self.asked

    def refresh(self, model_ids: list[str]) -> None:
        """Replace the copy with fresh records. Any failure or an empty result keeps the old copy."""
        try:
            models: dict[str, dict] = {}
            for model_id in model_ids:
                body = self.fetch(f"{BASE}/model/{model_id}")
                if body is None:
                    log.warning("OpenRouter has no model %s; skipped", model_id)
                    continue
                models[model_id] = body["data"]
            body = self.fetch(f"{BASE}/endpoints/zdr")
            if body is None:
                raise ValueError("the ZDR list returned 404")
            if not models:
                raise ValueError("no model records fetched")
            zdr = {i: [e for e in body["data"] if e["model_id"] == i] for i in models}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            log.warning("OpenRouter catalogue refresh failed, keeping the old copy: %r", e)
            return
        self.fetched_at = datetime.now().astimezone()
        self.models, self.zdr, self.asked = models, zdr, set(model_ids)
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(
                {
                    "fetched_at": self.fetched_at.isoformat(),
                    "models": self.models,
                    "zdr": self.zdr,
                    "asked": sorted(self.asked),
                }
            )
        )
        os.replace(tmp, self.path)

    def raw(self, model_id: str) -> dict | None:
        return self.models.get(model_id)

    def capabilities(self, model_id: str) -> Capabilities | None:
        rec = self.models.get(model_id)
        if rec is None:
            return None
        reasoning = rec.get("reasoning") or {}
        # a word Ka has no row for cannot be offered or budgeted
        efforts = tuple(e for e in reasoning.get("supported_efforts") or () if e in EFFORT_WORDS)
        default = reasoning.get("default_effort")
        endpoints = self.zdr.get(model_id, [])
        zdr_tools = [e for e in endpoints if "tools" in e.get("supported_parameters", [])]
        limits = [e["max_completion_tokens"] for e in endpoints if e.get("max_completion_tokens")]
        fallback = (rec.get("top_provider") or {}).get("max_completion_tokens")
        return Capabilities(
            id=model_id,
            name=rec.get("name") or model_id,
            vision="image" in rec.get("architecture", {}).get("input_modalities", []),
            tools="tools" in rec.get("supported_parameters", []),
            efforts=efforts,
            default_effort=default if default in EFFORT_WORDS else None,
            can_turn_off=bool(reasoning) and not reasoning.get("mandatory") and "none" in efforts,
            zdr_ok=bool(zdr_tools),
            max_completion_tokens=max(limits) if limits else fallback,
            canonical_slug=rec.get("canonical_slug") or None,
        )
