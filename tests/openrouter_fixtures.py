"""Recorded OpenRouter records (tests/fixtures/openrouter) served as if fetched."""

import json
from pathlib import Path

from server.integrations.openrouter_catalog import BASE

FIXTURES = Path(__file__).parent / "fixtures" / "openrouter"


def recorded(url: str) -> dict | None:
    if url == f"{BASE}/endpoints/zdr":
        return json.loads((FIXTURES / "zdr.json").read_text())
    model_id = url.removeprefix(f"{BASE}/model/")
    f = FIXTURES / f"model_{model_id.replace('/', '_')}.json"
    return json.loads(f.read_text()) if f.exists() else None
