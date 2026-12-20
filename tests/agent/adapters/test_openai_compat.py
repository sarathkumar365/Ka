from types import SimpleNamespace as NS

import httpx2 as httpx
import openai
import pytest

from server.agent.adapters.openai_compat import (
    OpenAICompatAdapter,
    build_adapter,
    output_budget,
)
from server.agent.core import AdapterError
from server.config import ModelConfig
from server.integrations.openrouter_catalog import Capabilities

REQ = httpx.Request("POST", "http://x/v1/chat/completions")


def rate_limit():
    return openai.RateLimitError("slow", response=httpx.Response(429, request=REQ), body=None)


def auth_error():
    return openai.AuthenticationError(
        "bad key sk-secret", response=httpx.Response(401, request=REQ), body=None
    )


def good(tool_calls=None):
    msg = NS(content="hi", tool_calls=tool_calls)
    return NS(choices=[NS(message=msg)], usage=NS(prompt_tokens=3, completion_tokens=2))


class FakeClient:
    def __init__(self, script):
        self.script, self.calls = list(script), 0
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kwargs):
        self.calls += 1
        self.last = kwargs
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def adapter(script, sleeps):
    return OpenAICompatAdapter(
        "m", None, "sk-secret", client=FakeClient(script), sleep=sleeps.append
    )


def test_retries_rate_limit_then_succeeds():
    sleeps = []
    reply = adapter([rate_limit(), rate_limit(), good()], sleeps).complete([], [])
    assert reply.text == "hi" and len(sleeps) == 2 and sleeps[1] > sleeps[0]


def test_auth_error_fails_at_once_and_message_hides_key():
    sleeps = []
    with pytest.raises(AdapterError) as e:
        adapter([auth_error()], sleeps).complete([], [])
    assert not sleeps and "sk-secret" not in str(e.value)


def test_gives_up_after_max_tries_with_clear_message():
    timeout = openai.APITimeoutError(request=REQ)
    with pytest.raises(AdapterError, match="unavailable"):
        adapter([timeout] * 3, []).complete([], [])


def test_maps_tool_calls_and_usage():
    calls = [
        NS(id="c1", function=NS(name="get_profile", arguments="{}")),
        NS(id="c2", function=NS(name="get_jobs", arguments='{"include_retired": true}')),
    ]
    reply = adapter([good(calls)], []).complete([], [])
    assert [(c.id, c.name, c.arguments) for c in reply.tool_calls] == [
        ("c1", "get_profile", "{}"),
        ("c2", "get_jobs", '{"include_retired": true}'),
    ]
    assert reply.usage.prompt_tokens == 3


def test_openrouter_needs_key_in_env():
    cfg = ModelConfig(provider="openrouter", model="m")
    with pytest.raises(AdapterError, match="OPENROUTER_API_KEY"):
        build_adapter(cfg, env={})


def test_sdk_level_retries_are_off_so_calls_cannot_multiply():
    a = build_adapter(ModelConfig(provider="ollama", model="m"))
    assert a.client.max_retries == 0


def test_reply_without_choices_is_an_adapter_error():
    empty = NS(choices=[], usage=None)
    with pytest.raises(AdapterError, match="no choices"):
        adapter([empty], []).complete([], [])


def test_openai_provider_needs_its_own_key_and_uses_default_endpoint():
    cfg = ModelConfig(provider="openai", model="m")
    with pytest.raises(AdapterError, match="OPENAI_API_KEY"):
        build_adapter(cfg, env={})
    a = build_adapter(cfg, env={"OPENAI_API_KEY": "sk-x"})
    assert "openai.com" in str(a.client.base_url)


def test_out_of_credits_fails_at_once_with_a_clear_message():
    broke = openai.RateLimitError(
        "no credits",
        response=httpx.Response(429, request=REQ),
        body={"code": "credit_balance_exhausted", "type": "insufficient_quota", "message": "x"},
    )
    sleeps = []
    with pytest.raises(AdapterError, match="no credits"):
        adapter([broke], sleeps).complete([], [])
    assert not sleeps


def test_zdr_sends_provider_options():
    client = FakeClient([good()])
    a = OpenAICompatAdapter("m", None, "k", client=client, zdr=True)
    a.complete([{"role": "user", "content": "x"}], [])
    assert client.last["extra_body"] == {"provider": {"zdr": True, "data_collection": "deny"}}


def test_only_pins_providers():
    client = FakeClient([good()])
    a = OpenAICompatAdapter("m", None, "k", client=client, zdr=True, only=["amazon-bedrock"])
    a.complete([], [])
    assert client.last["extra_body"]["provider"]["only"] == ["amazon-bedrock"]


def test_fallbacks_cache_and_reasoning_reach_the_body():
    fake = FakeClient([good()])
    a = OpenAICompatAdapter(
        "m1", None, "k", client=fake, fallbacks=["m2"], cache=True, reasoning="high",
        provider="openrouter",
    )
    a.complete([{"role": "system", "content": "S"}, {"role": "user", "content": "u"}], [])
    body = fake.last
    assert body["extra_body"]["models"] == ["m1", "m2"]
    assert body["extra_body"]["reasoning"] == {"effort": "high"}
    off = FakeClient([good()])
    OpenAICompatAdapter(
        "m", None, "k", client=off, reasoning="none", provider="openrouter"
    ).complete([], [])
    assert off.last["extra_body"]["reasoning"] == {"effort": "none"}  # OpenRouter's "thinking off"
    direct = FakeClient([good()])  # OpenAI itself: top-level field, and tools need it off
    OpenAICompatAdapter("m", None, "k", client=direct, reasoning="none").complete([], [])
    assert direct.last["reasoning_effort"] == "none"
    assert "extra_body" not in direct.last
    assert body["messages"][0]["content"][0] == {
        "type": "text", "text": "S", "cache_control": {"type": "ephemeral"}
    }
    assert body["messages"][1] == {"role": "user", "content": "u"}


def test_usage_cost_and_cache_hits_are_read():
    from decimal import Decimal

    resp = good()
    resp.usage = NS(prompt_tokens=900, completion_tokens=5, cost=0.0012,
                    prompt_tokens_details=NS(cached_tokens=800))
    r = OpenAICompatAdapter("m", None, "k", client=FakeClient([resp])).complete([], [])
    assert r.usage.cost_usd == Decimal("0.0012") and r.usage.cached_tokens == 800


def test_plain_usage_has_no_cost():
    r = OpenAICompatAdapter("m", None, "k", client=FakeClient([good()])).complete([], [])
    assert r.usage.cost_usd is None and r.usage.cached_tokens == 0


def test_fallbacks_need_openrouter():
    with pytest.raises(ValueError):
        ModelConfig(provider="openai", model="m", fallbacks=["x"])


def test_output_cap_uses_each_providers_name_and_a_cut_reply_fails():
    for provider, key in (("openai", "max_completion_tokens"), ("openrouter", "max_tokens")):
        client = FakeClient([good()])
        OpenAICompatAdapter(
            "m", None, "k", client=client, max_output_tokens=900, provider=provider
        ).complete([{"role": "user", "content": "x"}], [])
        assert client.last[key] == 900
    cut = good()
    cut.choices[0].finish_reason = "length"
    with pytest.raises(AdapterError, match="cut off"):
        adapter([cut], []).complete([{"role": "user", "content": "x"}], [])


def test_openai_model_that_refuses_reasoning_effort_is_called_without_it():
    refused = openai.BadRequestError(
        "Unsupported parameter: 'reasoning_effort' sk-secret",
        response=httpx.Response(400, request=REQ),
        body={"param": "reasoning_effort"},
    )
    fake = FakeClient([refused, good(), good()])
    a = OpenAICompatAdapter("m", None, "k", client=fake, reasoning="none")
    assert a.complete([], []).text == "hi"
    assert "reasoning_effort" not in fake.last and fake.calls == 2
    a.complete([], [])  # remembered: no second refusal
    assert "reasoning_effort" not in fake.last and fake.calls == 3
    other = openai.BadRequestError(
        "bad sk-secret", response=httpx.Response(400, request=REQ), body={"param": "tools"}
    )
    with pytest.raises(AdapterError) as err:
        OpenAICompatAdapter("m", None, "k", client=FakeClient([other])).complete([], [])
    assert str(err.value) == "model call failed: BadRequestError (field tools)"


def caps(**kw):
    kw = {"id": "m", "name": "m", "vision": False, "tools": True, "efforts": (),
          "default_effort": None, "can_turn_off": False, "zdr_ok": True,
          "max_completion_tokens": None, "canonical_slug": None} | kw  # fmt: skip
    return Capabilities(**kw)


def or_adapter(client, **kw):
    return OpenAICompatAdapter(
        "z-ai/glm-5.3", None, "k", client=client, provider="openrouter", **kw
    )


def test_reply_carries_reasoning_and_model():
    details = [{"type": "reasoning.encrypted", "data": "x"}]
    resp = good()
    resp.choices[0].message.reasoning_details = details
    resp.model = "openai/gpt-6.1-terra"
    resp.usage.completion_tokens_details = NS(reasoning_tokens=12)
    r = adapter([resp], []).complete([], [])
    assert (r.reasoning_details, r.model, r.usage.reasoning_tokens) == (
        details, "openai/gpt-6.1-terra", 12,
    )  # fmt: skip
    plain = adapter([good()], []).complete([], [])
    assert (plain.reasoning_details, plain.model, plain.usage.reasoning_tokens) == (None, "", 0)


def test_effort_sent_as_reasoning_object_with_its_budget():
    fake = FakeClient([good()])
    or_adapter(fake, reasoning="high").complete([], [])
    assert fake.last["extra_body"]["reasoning"] == {"effort": "high"}
    assert fake.last["max_tokens"] == 40000


def test_budget_capped_by_model():
    assert output_budget("max", caps(max_completion_tokens=32000), 8000) == 32000
    assert output_budget(None, caps(default_effort="medium"), 8000) == 16000
    assert output_budget("low", None, 20000) == 20000
    assert output_budget(None, None, 900) == 900
    assert output_budget("low", caps(max_completion_tokens=12000), 20000) == 12000


def test_fallback_without_effort_left_out():
    glm = caps(id="z-ai/glm-5.3", efforts=("max", "high", "low"))
    sonnet = caps(id="anthropic/claude-sonnet-5.5", efforts=("high", "medium", "low"))
    table = {c.id: c for c in (glm, sonnet)}
    fake = FakeClient([good()])
    a = or_adapter(
        fake, reasoning="medium", capabilities=table.get,
        fallbacks=["z-ai/glm-5.3", "anthropic/claude-sonnet-5.5"],
    )  # fmt: skip
    a.complete([], [])
    assert fake.last["extra_body"]["models"] == ["z-ai/glm-5.3", "anthropic/claude-sonnet-5.5"]
    only_glm = FakeClient([good()])
    or_adapter(
        only_glm, reasoning="medium", capabilities=table.get, fallbacks=["z-ai/glm-5.3"]
    ).complete([], [])
    assert "models" not in only_glm.last.get("extra_body", {})
    assert "allow_fallbacks" not in only_glm.last.get("extra_body", {}).get("provider", {})
    text_only = FakeClient([good()])
    img = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "u"}}]}]
    or_adapter(
        text_only, capabilities=table.get, fallbacks=["anthropic/claude-sonnet-5.5"]
    ).complete(img, [])
    assert "models" not in text_only.last.get("extra_body", {})  # sonnet here has no vision


def test_no_effort_chosen_sends_no_reasoning_and_keeps_fallbacks():
    primary = caps(id="z-ai/glm-5.3", default_effort="medium", efforts=("high", "medium", "low"))
    glm = caps(id="acme/glm", efforts=("max", "high", "low"))
    sonnet = caps(id="anthropic/claude-sonnet-5.5", efforts=("high", "medium", "low"))
    table = {c.id: c for c in (primary, glm, sonnet)}
    fake = FakeClient([good()])
    or_adapter(
        fake, reasoning=None, capabilities=table.get,
        fallbacks=["acme/glm", "anthropic/claude-sonnet-5.5"],
    ).complete([], [])  # fmt: skip
    extra = fake.last["extra_body"]
    assert "reasoning" not in extra and "reasoning_effort" not in fake.last
    assert extra["models"] == ["z-ai/glm-5.3", "acme/glm", "anthropic/claude-sonnet-5.5"]


def test_retry_without_thinking_once():
    class Strict(FakeClient):
        def _create(self, **kwargs):
            if any("reasoning_details" in m for m in kwargs["messages"]):
                self.calls += 1
                self.sent = kwargs["messages"]
                raise bad
            return super()._create(**kwargs)

    bad = openai.BadRequestError(
        "bad sk-secret", response=httpx.Response(400, request=REQ), body={"param": "messages"}
    )
    history = [
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "a", "reasoning_details": [{"data": "x"}]},
    ]
    fake = Strict([good()])
    a = OpenAICompatAdapter("m", None, "k", client=fake)
    assert a.complete(history, []).text == "hi"
    assert fake.calls == 2 and all("reasoning_details" not in m for m in fake.last["messages"])
    assert "reasoning_details" in history[1]  # the caller's history is untouched
    both = FakeClient([bad, bad])
    with pytest.raises(AdapterError) as err:
        OpenAICompatAdapter("m", None, "k", client=both).complete(history[:1], [])
    assert both.calls == 1 and "sk-secret" not in str(err.value)  # no thinking sent: no retry
    twice = FakeClient([bad, bad])
    with pytest.raises(AdapterError) as err:
        OpenAICompatAdapter("m", None, "k", client=twice).complete(history, [])
    assert twice.calls == 2 and "sk-secret" not in str(err.value)


def test_none_only_when_allowed():
    locked = caps(id="z-ai/glm-5.3", efforts=("max", "high", "low"), can_turn_off=False)
    fake = FakeClient([good()])
    or_adapter(fake, reasoning="none", capabilities=lambda _id: locked).complete([], [])
    assert "reasoning" not in fake.last.get("extra_body", {})
    free = caps(id="z-ai/glm-5.3", efforts=("none", "low"), can_turn_off=True)
    fake = FakeClient([good()])
    or_adapter(fake, reasoning="none", capabilities=lambda _id: free).complete([], [])
    assert fake.last["extra_body"]["reasoning"] == {"effort": "none"}


def test_unmatched_dated_name_warns_once_per_name(caplog, monkeypatch):
    monkeypatch.setattr("server.agent.adapters.openai_compat._WARNED", set())
    for _ in range(3):
        resp = good()
        resp.model = "elsewhere/x-9"
        with caplog.at_level("WARNING"):
            or_adapter(FakeClient([resp])).complete([], [])
    assert [r.getMessage() for r in caplog.records].count(
        "model answered under a name not in the request: elsewhere/x-9"
    ) == 1


def test_reply_model_is_the_requested_id_when_provider_names_a_dated_slug(caplog):
    terra = caps(id="z-ai/glm-5.3", canonical_slug="z-ai/glm-5.3-20260816")
    other = caps(id="acme/b", canonical_slug="acme/b-1")
    table = {c.id: c for c in (terra, other)}

    def run(answered):
        resp = good()
        resp.model = answered
        a = or_adapter(FakeClient([resp]), fallbacks=["acme/b"], capabilities=table.get)
        return a.complete([], []).model

    assert run("z-ai/glm-5.3-20260816") == "z-ai/glm-5.3"  # the chosen model, dated
    assert run("acme/b-1") == "acme/b"  # a fallback sent in this call
    assert run("acme/b") == "acme/b"  # exact
    with caplog.at_level("WARNING"):
        assert run("elsewhere/x-9") == "elsewhere/x-9"  # not ours: kept, one warning
    assert [r.getMessage() for r in caplog.records].count(
        "model answered under a name not in the request: elsewhere/x-9"
    ) == 1


# --- streaming (F-009) ---


def chunk(content=None, tool_calls=None, finish=None, usage=None, model="m", details=None):
    delta = NS(content=content, tool_calls=tool_calls, reasoning_details=details)
    return NS(choices=[NS(delta=delta, finish_reason=finish)], usage=usage, model=model)


class FakeStream:
    """Iterates scripted chunks; raises a provider error after `fail_after` of them."""

    def __init__(self, chunks, fail_after=None):
        self.chunks, self.fail_after = chunks, fail_after
        self.closed = False

    def close(self):
        self.closed = True

    def __iter__(self):
        for i, c in enumerate(self.chunks):
            if self.fail_after is not None and i == self.fail_after:
                break
            yield c
        if self.fail_after is not None:
            raise openai.APIError("upstream", request=REQ, body=None)


def tc(i, id=None, name=None, args=None):
    return NS(index=i, id=id, function=NS(name=name, arguments=args))


def test_stream_assembles_same_reply_as_whole_call():
    pieces = []
    stream = FakeStream([
        chunk(content="Let me "), chunk(content="check."),
        chunk(tool_calls=[tc(0, "c1", "search", '{"q":'), tc(1, "c2", "read", "")]),
        chunk(tool_calls=[tc(1, args='{"url":"u"}'), tc(0, args='"x"}')]),
        chunk(finish="tool_calls"),
        chunk(usage=NS(prompt_tokens=7, completion_tokens=5)),
    ])  # fmt: skip
    a = adapter([stream], [])
    reply = a.complete([], [{"type": "function"}], on_text=pieces.append)
    assert pieces == ["Let me ", "check."]
    assert reply.text == "Let me check."
    assert [(c.id, c.name, c.arguments) for c in reply.tool_calls] == [
        ("c1", "search", '{"q":"x"}'), ("c2", "read", '{"url":"u"}')]  # fmt: skip
    assert reply.usage.prompt_tokens == 7 and reply.usage.completion_tokens == 5
    assert a.client.last["stream"] is True
    assert a.client.last["stream_options"] == {"include_usage": True}


def test_stream_joins_reasoning_pieces_by_index():
    def d(**kw):
        return {"type": "reasoning.text", "index": 0, **kw}

    stream = FakeStream([
        chunk(details=[d(text="Think", signature=None)]),
        chunk(details=[d(text="ing", signature="sig")]),
        chunk(content="ok", finish="stop"),
    ])  # fmt: skip
    reply = adapter([stream], []).complete([], [], on_text=lambda t: None)
    assert reply.reasoning_details == [
        {"type": "reasoning.text", "index": 0, "text": "Thinking", "signature": "sig"}
    ]


def test_stream_error_after_text_raises_without_retry():
    stream = FakeStream([chunk(content="Half")], fail_after=1)
    a = adapter([stream, good()], [])
    with pytest.raises(AdapterError):
        a.complete([], [], on_text=lambda t: None)
    assert a.client.calls == 1


def test_stream_retries_rate_limit_before_any_text():
    a = adapter([rate_limit(), FakeStream([chunk(content="hi", finish="stop")])], [])
    assert a.complete([], [], on_text=lambda t: None).text == "hi"


def test_stream_cut_off_at_limit_still_raises():
    stream = FakeStream([chunk(content="Half"), chunk(finish="length")])
    with pytest.raises(AdapterError, match="cut off"):
        adapter([stream], []).complete([], [], on_text=lambda t: None)


def test_stream_that_fails_is_closed_and_tool_calls_without_ids_get_one():
    stream = FakeStream([chunk(content="Half")], fail_after=1)
    with pytest.raises(AdapterError):
        adapter([stream], []).complete([], [], on_text=lambda t: None)
    assert stream.closed  # its connection goes back to the pool
    ok = FakeStream([chunk(tool_calls=[tc(0, None, "a", "{}"), tc(1, None, "b", "{}")])])
    reply = adapter([ok], []).complete([], [{"type": "function"}], on_text=lambda t: None)
    ids = [c.id for c in reply.tool_calls]
    assert all(ids) and len(set(ids)) == 2 and ok.closed
