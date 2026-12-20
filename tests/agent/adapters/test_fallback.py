import openai
import pytest

from server.agent.adapters.fake import FakeAdapter, Partial
from server.agent.adapters.fallback import FallbackAdapter
from server.agent.adapters.openai_compat import OpenAICompatAdapter, build_adapter
from server.agent.core import AdapterError, Reply
from server.config import ModelConfig

from .test_openai_compat import REQ, FakeClient, httpx


class Boom:
    model = "qwen3:8b"

    def complete(self, messages, tools, tool_choice=None):
        raise AdapterError("model unavailable after retries")


def test_fallback_on_local_error():
    seen = []
    adapter = FallbackAdapter(Boom(), FakeAdapter([Reply(text="vendor")]), seen.append)
    assert adapter.model == "qwen3:8b"
    assert adapter.complete([], []).text == "vendor"
    assert seen == ["model unavailable after retries"]


def test_bad_request_falls_back():  # a local model without tool support answers 400
    bad = openai.BadRequestError("no tools", response=httpx.Response(400, request=REQ), body=None)
    local = OpenAICompatAdapter("m", "http://x", "k", client=FakeClient([bad]), max_tries=1)
    adapter = FallbackAdapter(local, FakeAdapter([Reply(text="vendor")]), lambda reason: None)
    assert adapter.complete([], []).text == "vendor"


def test_build_adapter_passes_max_tries():
    cfg = ModelConfig(provider="ollama", model="m")
    assert build_adapter(cfg, {}, max_tries=1).max_tries == 1
    assert build_adapter(cfg, {}).max_tries == 3


def test_model_is_the_one_asked_first_and_the_reply_names_who_answered():
    from server.loops.runner import BudgetAdapter
    from server.tracing import TracedAdapter

    charged = []

    class Budget:
        check = staticmethod(lambda: None)
        charge_model = staticmethod(lambda usage, model: charged.append(model))

    vendor = FakeAdapter([Reply(text="v", model="acme/big")])
    traced = TracedAdapter(FallbackAdapter(Boom(), vendor, lambda r: None), "chat")
    budget = BudgetAdapter(traced, Budget())
    reply = budget.complete([], [])
    assert reply.model == "acme/big" and charged == ["acme/big"]  # who answered: the reply
    assert traced.model == budget.model == "qwen3:8b"  # asked first, even after a fallback


def test_unreadable_local_reply_falls_back():
    class Garbled:
        model = "qwen3:8b"

        def complete(self, messages, tools, tool_choice=None):
            raise AttributeError("'NoneType' object has no attribute 'name'")

    seen = []
    adapter = FallbackAdapter(Garbled(), FakeAdapter([Reply(text="vendor")]), seen.append)
    assert adapter.complete([], []).text == "vendor"
    assert seen == ["local model reply unreadable"]


def test_empty_local_reply_falls_back():
    seen = []
    local = FakeAdapter([Reply(text="  ")])
    adapter = FallbackAdapter(local, FakeAdapter([Reply(text="vendor")]), seen.append)
    assert adapter.complete([], []).text == "vendor"
    assert seen == ["local model gave no answer"]


def test_loopback_model_ignores_proxy_variables():
    def trusts_env(url):
        cfg = ModelConfig(provider="ollama", model="m", base_url=url)
        return build_adapter(cfg, {}).client._client.trust_env

    assert not trusts_env("http://localhost:11434/v1")
    assert not trusts_env("http://127.0.0.1:1234/v1")
    assert trusts_env("http://gpu-box.example:11434/v1")  # another machine may need the proxy


def test_no_switch_to_backup_after_text_went_out():
    primary = FakeAdapter([Partial("Hal", AdapterError("dropped"))])
    backup = FakeAdapter([Reply(text="backup")])
    reasons, shown = [], []
    with pytest.raises(AdapterError):
        FallbackAdapter(primary, backup, reasons.append).complete([], [], on_text=shown.append)
    assert shown == ["Hal"] and backup.calls == [] and reasons == []
