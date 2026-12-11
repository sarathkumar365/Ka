import openai

from server.agent.adapters.base import AdapterError, Reply
from server.agent.adapters.fake import FakeAdapter
from server.agent.adapters.fallback import FallbackAdapter
from server.agent.adapters.openai_compat import OpenAICompatAdapter, build_adapter
from server.config import ModelConfig

from .test_openai_compat import REQ, FakeClient, httpx


class Boom:
    model = "qwen3:8b"

    def complete(self, messages, tools):
        raise AdapterError("model unavailable after retries")


def test_fallback_on_local_error():
    seen = []
    adapter = FallbackAdapter(Boom(), FakeAdapter([Reply(text="vendor")]), seen.append)
    assert adapter.complete([], []).text == "vendor"
    assert seen == ["model unavailable after retries"]
    assert adapter.model == "qwen3:8b"


def test_bad_request_falls_back():  # a local model without tool support answers 400
    bad = openai.BadRequestError("no tools", response=httpx.Response(400, request=REQ), body=None)
    local = OpenAICompatAdapter("m", "http://x", "k", client=FakeClient([bad]), max_tries=1)
    adapter = FallbackAdapter(local, FakeAdapter([Reply(text="vendor")]), lambda reason: None)
    assert adapter.complete([], []).text == "vendor"


def test_build_adapter_passes_max_tries():
    cfg = ModelConfig(provider="ollama", model="m")
    assert build_adapter(cfg, {}, max_tries=1).max_tries == 1
    assert build_adapter(cfg, {}).max_tries == 3
