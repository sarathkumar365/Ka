import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from server.config import Config, ModelConfig
from server.integrations.openrouter_catalog import (
    BASE,
    Catalog,
    configured_openrouter_ids,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "openrouter"

# id -> (efforts, can_turn_off, vision), from the spec's live table
LIVE = {
    "openai/gpt-6.1-terra": (("max", "xhigh", "high", "medium", "low", "none"), True, True),
    "z-ai/glm-5.3": (("max", "high", "low"), False, False),
    "anthropic/claude-sonnet-5.5": (("max", "xhigh", "high", "medium", "low"), False, True),
    "anthropic/claude-opus-5.5": (("max", "xhigh", "high", "medium", "low"), False, True),
    "moonshotai/kimi-k3.1-pro": (("max", "high", "low", "none"), True, True),
    "google/gemini-4-neon": (("xhigh", "high", "medium", "low"), False, True),
}


def recorded(url: str) -> dict | None:
    if url == f"{BASE}/endpoints/zdr":
        return json.loads((FIXTURES / "zdr.json").read_text())
    model_id = url.removeprefix(f"{BASE}/model/")
    f = FIXTURES / f"model_{model_id.replace('/', '_')}.json"
    return json.loads(f.read_text()) if f.exists() else None


@pytest.fixture
def path(tmp_path):
    return tmp_path / "local" / "model_catalog.json"


def test_capabilities_match_live_table(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(list(LIVE))
    for model_id, (efforts, can_turn_off, vision) in LIVE.items():
        cap = cat.capabilities(model_id)
        assert cap.efforts == efforts and cap.can_turn_off is can_turn_off
        assert cap.vision is vision and cap.tools and cap.zdr_ok
        assert cap.max_completion_tokens and cap.name
    assert cat.capabilities("openai/gpt-6.1-terra").default_effort == "medium"
    assert cat.capabilities("openai/gpt-6.1-terra").canonical_slug == "openai/gpt-6.1-terra-20261026"
    assert cat.capabilities("moonshotai/kimi-k3.1-pro").max_completion_tokens == 1048575


def test_refresh_writes_file_and_load_reads_it(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(list(LIVE))
    again = Catalog(path)
    again.load()
    assert {i: again.capabilities(i) for i in LIVE} == {i: cat.capabilities(i) for i in LIVE}
    assert again.raw("z-ai/glm-5.3")["id"] == "z-ai/glm-5.3"
    assert not path.with_suffix(".json.tmp").exists()


def test_failed_refresh_keeps_old_copy(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(list(LIVE))
    before = path.read_text()

    def down(url):
        raise httpx.ConnectError("no network")

    cat.fetch = down
    cat.refresh(list(LIVE))
    assert path.read_text() == before
    assert cat.capabilities("z-ai/glm-5.3") is not None


def test_404_id_is_skipped(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(["z-ai/glm-5.3", "nobody/no-such-model"])
    assert cat.capabilities("nobody/no-such-model") is None
    assert cat.capabilities("z-ai/glm-5.3") is not None


def test_empty_catalogue_offers_default_only(path):
    cat = Catalog(path)
    cat.load()
    assert cat.capabilities("z-ai/glm-5.3") is None and cat.raw("z-ai/glm-5.3") is None
    assert cat.is_stale(datetime.now(UTC))


def test_stale_after_a_day(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(["z-ai/glm-5.3"])
    now = datetime.now(UTC)
    assert not cat.is_stale(now) and cat.is_stale(now + timedelta(hours=24, seconds=1))


def test_configured_ids_cover_every_openrouter_category(tmp_path):
    def m(model, provider="openrouter", fallbacks=(), choices=()):
        return ModelConfig(
            provider=provider, model=model, fallbacks=list(fallbacks), choices=list(choices)
        )

    cfg = Config(
        data_repo=tmp_path,
        models={
            "chat": m("a/one", fallbacks=["b/two", "a/one"], choices=["c/three", "b/two"]),
            "extraction": m("b/two"),
            "local": m("llama3", provider="ollama"),
        },
    )
    assert configured_openrouter_ids(cfg) == ["a/one", "b/two", "c/three"]


def good_catalogue(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(list(LIVE))
    return cat, path.read_text()


def test_zdr_404_keeps_old_copy(path):
    cat, before = good_catalogue(path)
    cat.fetch = lambda url: None if url.endswith("/endpoints/zdr") else recorded(url)
    cat.refresh(list(LIVE))
    assert path.read_text() == before and cat.capabilities("z-ai/glm-5.3").zdr_ok


@pytest.mark.parametrize("ids", [[], ["nobody/no-such-model"]])
def test_refresh_with_no_records_keeps_old_copy(path, ids):
    cat, before = good_catalogue(path)
    cat.refresh(ids)
    assert path.read_text() == before and cat.capabilities("z-ai/glm-5.3") is not None


@pytest.mark.parametrize("bad", [{}, {"data": [{"no": "model_id"}]}])
def test_malformed_body_keeps_old_copy(path, bad):
    cat, before = good_catalogue(path)
    cat.fetch = lambda url: bad
    cat.refresh(list(LIVE))
    assert path.read_text() == before and cat.capabilities("z-ai/glm-5.3") is not None


def test_bad_json_from_fetch_keeps_old_copy(path):
    cat, before = good_catalogue(path)

    def bad_json(url):
        raise json.JSONDecodeError("bad", "", 0)

    cat.fetch = bad_json
    cat.refresh(list(LIVE))
    assert path.read_text() == before


@pytest.mark.parametrize("text", ["{not json", '{"fetched_at": "2026-12-18T00:00:00+00:00"}'])
def test_corrupt_file_loads_as_empty(path, text):
    path.parent.mkdir(parents=True)
    path.write_text(text)
    cat = Catalog(path)
    cat.load()
    assert cat.capabilities("z-ai/glm-5.3") is None and cat.is_stale(datetime.now(UTC))


def test_unknown_effort_words_are_dropped(path):
    cat = Catalog(path, fetch=recorded)
    cat.refresh(["z-ai/glm-5.3"])
    cat.models["z-ai/glm-5.3"]["reasoning"] |= {
        "supported_efforts": ["max", "turbo", "low"], "default_effort": "turbo",
    }  # fmt: skip
    cap = cat.capabilities("z-ai/glm-5.3")
    assert cap.efforts == ("max", "low") and cap.default_effort is None
