from server.agent.tools import run_tool
from server.store.db import Db


def test_propose_memory_queues_with_conversation_as_source(ctx):
    ctx.db, ctx.conversation_id = Db(":memory:", "avery"), "C-1"
    out = run_tool("propose_memory", {"topic": "bike", "text": "Owns a bike", "type": "fact"}, ctx)
    assert out["queued"] is True
    [item] = ctx.db.list_pending()
    assert item.source == "C-1" and item.payload["text"] == "Owns a bike"
    assert run_tool("propose_memory", {"topic": "bike", "text": "owns a bike"}, ctx)["reason"] == "duplicate"


def test_read_memory_returns_a_topic_or_lists_the_topics(ctx):
    got = run_tool("read_memory", {"topic": "work_style"}, ctx)
    assert got["id"] == "M-0001" and got["text"] == "Prefers remote roles"
    miss = run_tool("read_memory", {"topic": "celpip"}, ctx)
    assert miss["found"] is False and "work_style" in miss["topics"]
