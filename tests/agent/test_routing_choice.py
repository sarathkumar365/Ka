from server.agent.adapters import FallbackAdapter
from server.agent.local_detect import LocalServer
from server.agent.routing import build_job_factories
from server.config import Config, ModelChoice

OLLAMA = LocalServer("ollama", "http://localhost:11434/v1", ("qwen3:8b",))
KEYS = {"OPENROUTER_API_KEY": "k"}
OPUS = "anthropic/claude-opus-5.5"
CHAT = {
    "provider": "openrouter", "model": "acme/big", "reasoning": "high",
    "fallbacks": [OPUS, "acme/small"], "choices": [OPUS],
}  # fmt: skip


def factories(tmp_path, mode, capabilities=lambda _id: None):
    cfg = Config(data_repo=tmp_path, flags={"local_models": True}, models={"chat": CHAT})
    built, _, _ = build_job_factories(
        cfg, mode, 8000, detect=lambda skip_port: [OLLAMA], env=KEYS, capabilities=capabilities
    )
    return built


def test_choice_builds_chosen_model(tmp_path):
    lookup = lambda _id: None
    chat = factories(tmp_path, "vendor", lookup)["chat"]
    adapter = chat(choice=ModelChoice(OPUS, "low"))
    assert (adapter.model, adapter.reasoning) == (OPUS, "low")
    assert adapter.fallbacks == ["acme/small"]  # the chosen model is not its own fallback
    assert adapter.capabilities is lookup
    assert chat(choice=ModelChoice(OPUS, None)).reasoning is None  # that model's own default
    assert chat(choice=ModelChoice(None, "low")).model == "acme/big"
    assert chat().reasoning == "high"  # no choice: the configured default


def test_local_mode_builds_local_adapter(tmp_path):
    choice = ModelChoice(OPUS, "low")
    assert factories(tmp_path, "local_only")["chat"](choice=choice).model == "qwen3:8b"
    adapter = factories(tmp_path, "local_first")["chat"](choice=choice)
    assert isinstance(adapter, FallbackAdapter)
    assert (adapter.backup.model, adapter.backup.reasoning) == ("acme/big", "high")
