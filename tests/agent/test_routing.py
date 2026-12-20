import pytest

from server.agent.adapters import FallbackAdapter
from server.agent.adapters.openai_compat import OpenAICompatAdapter
from server.agent.core import AdapterError, Reply
from server.agent.local_detect import LocalServer
from server.agent.routing import adapter_for, build_job_factories
from server.config import Config, ConfigError
from server.users import user_config

OLLAMA = LocalServer("ollama", "http://localhost:11434/v1", ("qwen3:8b",))
KEYS = {"OPENROUTER_API_KEY": "k"}
VENDOR = {"provider": "openrouter", "model": "acme/big"}


def cfg(tmp_path, **models):
    return Config(
        data_repo=tmp_path,
        flags={"local_models": True},
        models={"chat": VENDOR, **models},
    )


def build(config, mode, found=(OLLAMA,), env=KEYS):
    return build_job_factories(config, mode, 8000, detect=lambda skip_port: list(found), env=env)


def test_vendor_mode_is_unchanged(tmp_path):
    def never(skip_port):
        raise AssertionError("vendor mode must not probe")

    factories, status, _ = build_job_factories(
        cfg(tmp_path), "vendor", 8000, detect=never, env=KEYS
    )
    assert factories["chat"]().model == "acme/big"
    assert status.as_dict()["local"] is None
    with pytest.raises(AdapterError, match="OPENROUTER_API_KEY"):  # still fails at boot
        build(cfg(tmp_path), "vendor", env={})


def test_local_first_wraps_every_job(tmp_path):
    factories, status, _ = build(cfg(tmp_path), "local_first")
    assert set(factories) == {
        "chat", "loops", "nightly_extraction", "page_summary", "category_suggestions"
    }  # fmt: skip
    for factory in factories.values():
        adapter = factory()
        assert isinstance(adapter, FallbackAdapter)
        assert (adapter.primary.model, adapter.primary.max_tries) == ("qwen3:8b", 1)
        assert adapter.backup.model == "acme/big"
    assert status.as_dict()["local"] == {"model": "qwen3:8b", "base_url": OLLAMA.base_url}


def test_local_first_records_fallback(tmp_path):
    factories, status, _ = build(cfg(tmp_path), "local_first")
    adapter = factories["chat"]()

    def down(messages, tools, tool_choice=None):
        raise AdapterError("model unavailable after retries")

    adapter.primary.complete = down
    adapter.backup.complete = lambda messages, tools, tool_choice=None: Reply(text="vendor")
    assert adapter.complete([], []).text == "vendor"
    assert status.as_dict()["fallbacks"] == {
        "chat": {"count": 1, "last_reason": "model unavailable after retries"}
    }


def test_local_only_has_no_fallback_and_needs_no_vendor_key(tmp_path):
    factories, _, _ = build(cfg(tmp_path), "local_only", env={})
    adapter = factories["chat"]()
    assert isinstance(adapter, OpenAICompatAdapter)
    assert adapter.model == "qwen3:8b"


def test_local_only_without_server_fails(tmp_path):
    with pytest.raises(ConfigError, match="no local model server found"):
        build(cfg(tmp_path), "local_only", found=())


def test_local_first_without_server_runs_vendor_only(tmp_path):
    factories, status, _ = build(cfg(tmp_path), "local_first", found=())
    assert factories["chat"]().model == "acme/big"
    assert status.as_dict()["local"] is None


def test_configured_local_used_without_detection(tmp_path):
    local = {"provider": "ollama", "model": "mine"}
    factories, _, _ = build(cfg(tmp_path, local=local), "local_first", found=())
    assert factories["chat"]().primary.model == "mine"


def test_models_local_must_be_local(tmp_path):
    with pytest.raises(ConfigError, match="models.local"):
        build(cfg(tmp_path, local=VENDOR), "local_only")


def test_tools_follow_the_boot_mode(tmp_path):
    # page summaries build their own adapter; strict mode must hold there too, per account
    plain = cfg(tmp_path)
    _, _, booted = build(plain, "local_only", env={})
    account = user_config(booted, "u1")
    assert adapter_for(account, "page_summary", env={}).model == "qwen3:8b"
    # a CLI command never boots routing: it keeps the vendor model
    assert adapter_for(plain, "page_summary", env=KEYS).model == "acme/big"


def test_auto_pick_skips_embedding_models(tmp_path):
    mixed = LocalServer("ollama", OLLAMA.base_url, ("nomic-embed-text:latest", "qwen3:8b"))
    factories, _, _ = build(cfg(tmp_path), "local_only", found=(mixed,))
    assert factories["chat"]().model == "qwen3:8b"
    only = LocalServer("ollama", OLLAMA.base_url, ("mxbai-embed-large",))
    with pytest.raises(ConfigError, match="no local model server found"):
        build(cfg(tmp_path), "local_only", found=(only,))
