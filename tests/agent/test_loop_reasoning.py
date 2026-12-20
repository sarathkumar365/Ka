from datetime import datetime

from server.agent.adapters import FakeAdapter
from server.agent.context import thinking_for
from server.agent.core import AdapterError, Reply, ToolCall
from server.agent.turn import run_turn
from server.store.db import Db

NOW = lambda: datetime(2031, 4, 5, 12, 0)


def tool(id):
    return ToolCall(id, "profile_get", "{}")


def ask(ctx, replies, asked="m1", conv=None, text="hi"):
    """One turn on an adapter whose model is `asked`; returns the adapter, db and conversation."""
    ctx.db = ctx.db or Db(":memory:", "avery")
    cid = conv or ctx.db.new_conversation(NOW())
    ctx.db.add_toolkit(cid, "profile", NOW())
    adapter = FakeAdapter(replies)
    adapter.model = asked
    run_turn(text, conv_id=cid, db=ctx.db, adapter=adapter, ctx=ctx, approve=lambda p: True, now=NOW)
    return adapter, cid


def details_sent(call):
    return [m.get("reasoning_details") for m in call if m["role"] == "assistant"]


def test_second_call_gets_first_calls_thinking(ctx):
    replies = [
        Reply(tool_calls=[tool("a")], model="m1", reasoning_details=[{"t": 1}]),
        Reply(tool_calls=[tool("b")], model="m1", reasoning_details=[{"t": 2}]),
        Reply(text="done", model="m1", reasoning_details=[{"t": 3}]),
    ]
    adapter, _ = ask(ctx, replies)
    assert details_sent(adapter.calls[0]) == []
    assert details_sent(adapter.calls[1]) == [[{"t": 1}]]
    assert details_sent(adapter.calls[2]) == [[{"t": 1}], [{"t": 2}]]
    assert all("model" not in m for call in adapter.calls for m in call)


def test_switched_model_gets_none(ctx):
    _, cid = ask(ctx, [Reply(text="one", model="m1", reasoning_details=[{"t": 1}])])
    second, _ = ask(ctx, [Reply(text="two", model="m2")], asked="m2", conv=cid, text="again")
    assert [d for d in details_sent(second.calls[0]) if d] == []


def test_fallback_reply_not_sent_to_chosen(ctx):
    replies = [
        Reply(tool_calls=[tool("a")], model="fb", reasoning_details=[{"t": "fb"}]),
        Reply(text="done", model="m1"),
    ]
    adapter, _ = ask(ctx, replies)
    assert [d for d in details_sent(adapter.calls[1]) if d] == []


def test_old_messages_without_model_send_nothing():
    history = [
        {"role": "assistant", "content": "old", "reasoning_details": [{"t": 0}]},
        {"role": "assistant", "content": "new", "model": "m1", "reasoning_details": [{"t": 1}]},
        {"role": "assistant", "content": "x", "model": "", "reasoning_details": [{"t": 2}]},
    ]
    sent = thinking_for(history, "m1")
    assert [m.get("reasoning_details") for m in sent] == [None, [{"t": 1}], None]
    assert all("model" not in m for m in sent)
    assert "model" in history[1]  # copies: the stored history is untouched
    assert [m.get("reasoning_details") for m in thinking_for(history, "")] == [None] * 3


def test_thinking_stored_on_message(ctx):
    replies = [
        Reply(tool_calls=[tool("a")], model="m1", reasoning_details=[{"t": 1}]),
        Reply(text="done", model="m1"),
    ]
    _, cid = ask(ctx, replies)
    first, final = [m for m in ctx.db.messages(cid) if m["role"] == "assistant"]
    assert first["model"] == "m1" and first["reasoning_details"] == [{"t": 1}]
    assert final["model"] == "m1" and "reasoning_details" not in final


def test_local_first_backup_thinking_never_goes_to_the_primary(ctx):
    from server.agent.adapters import FallbackAdapter

    class Local:
        model = "local"
        calls = 0

        def complete(self, messages, tools, tool_choice=None):
            Local.calls += 1
            if Local.calls == 1:
                raise AdapterError("down")
            self.seen = messages
            return Reply(text="done", model="local")

    backup = FakeAdapter([Reply(tool_calls=[tool("a")], model="vendor", reasoning_details=[{"t": 1}])])
    backup.model = "vendor"
    local = Local()
    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    ctx.db.add_toolkit(cid, "profile", NOW())
    adapter = FallbackAdapter(local, backup, lambda r: None)
    run_turn("hi", conv_id=cid, db=ctx.db, adapter=adapter, ctx=ctx, approve=lambda p: True, now=NOW)
    assert adapter.model == "local"
    assert [d for d in details_sent(local.seen) if d] == []
