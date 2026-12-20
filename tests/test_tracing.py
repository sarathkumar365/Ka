from datetime import datetime

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from server import tracing
from server.agent.adapters import FakeAdapter
from server.agent.core import AdapterError, Reply, ToolCall, Usage
from server.agent.turn import run_turn
from server.store.db import Db

NOW = lambda: datetime(2031, 4, 5, 12, 0)


@pytest.fixture
def memory_exporter(ctx):
    exporter = InMemorySpanExporter()
    cfg = ctx.config.model_copy(update={"flags": {"tracing": True}})
    assert tracing.setup_tracing(cfg, env={}, exporter=exporter) is True
    yield exporter
    tracing.shutdown_tracing()


def test_turn_model_and_tool_spans_nest(ctx, memory_exporter):
    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    ctx.db.add_toolkit(cid, "profile", NOW())
    replies = [
        Reply(tool_calls=[ToolCall("1", "profile_get", "{}")], usage=Usage(10, 2)),
        Reply(text="ok", usage=Usage(12, 1)),
    ]
    adapter = tracing.TracedAdapter(FakeAdapter(replies), task="chat")
    run_turn("who am I", conv_id=cid, db=ctx.db, adapter=adapter, ctx=ctx, approve=lambda p: True, now=NOW)
    spans = memory_exporter.get_finished_spans()
    by = {s.name: s for s in spans}
    assert {"turn", "model", "tool:profile_get"} <= by.keys()
    assert by["model"].parent.span_id == by["turn"].context.span_id
    assert by["tool:profile_get"].parent.span_id == by["turn"].context.span_id
    assert by["model"].attributes["langfuse.session.id"] == cid
    assert by["turn"].attributes["langfuse.user.id"] == "avery"
    assert by["model"].attributes["langfuse.observation.type"] == "generation"
    assert sum(s.attributes.get("gen_ai.usage.input_tokens", 0) for s in spans) == 22


def test_tracing_off_records_nothing(ctx):
    assert tracing.setup_tracing(ctx.config, env={}) is False


def test_tracing_on_without_keys_stays_off(ctx):
    cfg = ctx.config.model_copy(update={"flags": {"tracing": True}})
    assert tracing.setup_tracing(cfg, env={}) is False


def test_exporter_headers_for_langfuse(ctx):
    env = {"LANGFUSE_PUBLIC_KEY": "pk-lf-1", "LANGFUSE_SECRET_KEY": "sk-lf-2"}
    endpoint, headers = tracing.langfuse_target(env)
    assert endpoint == "http://localhost:3000/api/public/otel/v1/traces"
    assert headers["Authorization"] == "Basic cGstbGYtMTpzay1sZi0y"
    assert headers["x-langfuse-ingestion-version"] == "4"


def test_private_spans_carry_no_content(ctx, memory_exporter):
    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    ctx.db.mark_private(cid)
    chat = tracing.TracedAdapter(FakeAdapter([Reply(text="you spent 812.40", usage=Usage(10, 2))]), task="chat")
    run_turn("what did I spend at the cafe", conv_id=cid, db=ctx.db, adapter=chat, ctx=ctx,
             approve=lambda p: True, now=NOW)
    with tracing.private_content():  # extraction of a private chat runs outside any turn
        tracing.TracedAdapter(FakeAdapter([Reply(text="[]")]), task="extraction").complete([], [])
    with tracing.tool_span("finance_sum", {"ids": ["T-1"]}, private=lambda: True) as span:
        span.result("812.40")
    for s in memory_exporter.get_finished_spans():
        assert "langfuse.observation.input" not in s.attributes, s.name
        assert "langfuse.observation.output" not in s.attributes, s.name
    model = next(s for s in memory_exporter.get_finished_spans() if s.name == "model")
    assert model.attributes["gen_ai.usage.input_tokens"] == 10


def test_model_span_after_a_finance_tool_carries_no_content(ctx, memory_exporter):
    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    ctx.db.add_toolkit(cid, "finance", NOW())
    replies = [Reply(tool_calls=[ToolCall("1", "finance_coverage", "{}")]), Reply(text="812.40")]
    chat = tracing.TracedAdapter(FakeAdapter(replies), task="chat")
    run_turn("spend?", conv_id=cid, db=ctx.db, adapter=chat, ctx=ctx, approve=lambda p: True, now=NOW)
    models = [s for s in memory_exporter.get_finished_spans() if s.name == "model"]
    assert ctx.db.is_private(cid)  # the marker stays: same model, but the chat is finance now
    assert "langfuse.observation.input" not in models[-1].attributes


def test_chat_with_attachment_traces_no_content(ctx, memory_exporter):
    from tests.attachments.test_expand import add_doc

    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    ref = add_doc(ctx.config, ctx.db, "A-0000000000000002", "payslip: net 4100.00")
    ctx.db.bind_attachments([ref["id"]], cid)
    search = '{"attachment_id": "A-0000000000000002", "query": "net"}'
    replies = [Reply(tool_calls=[ToolCall("1", "files_search", search)]), Reply(text="net 4100.00")]
    chat = tracing.TracedAdapter(FakeAdapter(replies), task="chat")
    run_turn("my net pay?", conv_id=cid, db=ctx.db, adapter=chat, ctx=ctx,
             approve=lambda p: True, now=NOW, attachments=[ref])
    spans = memory_exporter.get_finished_spans()
    assert any(s.name == "tool:files_search" for s in spans)
    for s in spans:
        assert "langfuse.observation.input" not in s.attributes, s.name
        assert "langfuse.observation.output" not in s.attributes, s.name


def test_model_span_input_carries_no_thinking(memory_exporter):
    history = [{"role": "assistant", "content": "x", "reasoning_details": [{"text": "secret plan"}]}]
    tracing.TracedAdapter(FakeAdapter([Reply(text="ok")]), task="chat").complete(history, [])
    model = next(s for s in memory_exporter.get_finished_spans() if s.name == "model")
    assert "secret plan" not in model.attributes["langfuse.observation.input"]


def test_model_span_names_the_answering_model(memory_exporter):
    from server.agent.adapters.fallback import FallbackAdapter

    class Down:
        model = "local"

        def complete(self, messages, tools, tool_choice=None):
            raise AdapterError("down")

    vendor = FakeAdapter([Reply(text="ok", model="vendor")])
    traced = tracing.TracedAdapter(FallbackAdapter(Down(), vendor, lambda r: None), task="chat")
    traced.complete([], [])
    model = next(s for s in memory_exporter.get_finished_spans() if s.name == "model")
    assert traced.model == "local"
    assert model.attributes["gen_ai.request.model"] == "local"
    assert model.attributes["gen_ai.response.model"] == "vendor"


def test_span_records_reasoning_tokens(memory_exporter):
    inner = FakeAdapter([Reply(text="ok", model="z-ai/glm-5.3", usage=Usage(reasoning_tokens=120))])
    inner.model, inner.reasoning = "z-ai/glm-5.3", "high"
    tracing.TracedAdapter(inner, task="chat").complete([], [])
    model = next(s for s in memory_exporter.get_finished_spans() if s.name == "model")
    assert model.attributes["ka.requested_model"] == "z-ai/glm-5.3"
    assert model.attributes["ka.effort"] == "high"
    assert model.attributes["gen_ai.usage.reasoning_tokens"] == 120
