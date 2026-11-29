import json
from datetime import datetime

from server.agent.adapters import FakeAdapter, Reply, ToolCall
from server.agent.tools import ToolContext
from server.finance.store import CsvFinanceStore
from server.loops.agent_task import agent_task_body
from server.loops.runner import run_task
from server.loops.tasks import ScheduledTask, TaskStore
from server.memory.pending import approve_tool_write
from server.store.db import Db
from tests.conftest import git

NOW = datetime(2031, 4, 5, 12, 0)
PATCH = json.dumps({"target": "account", "op": "update", "key": "A-01", "fields": {"label": "Zed"}})


def commits(cfg):
    return int(git(cfg.data_repo, "rev-list", "--count", "HEAD"))


def run_agent(ctx, replies, brief="fix the label"):
    db = Db(ctx.config.db_path, ctx.config.user_id)
    s = TaskStore(db)
    tid = s.add(ScheduledTask(name="t", kind="agent", trigger={"type": "interval", "minutes": 60},
                              brief=brief, toolkits=["profile"], created_by="ka"), NOW)
    ctx.db = db

    def body(t, rc):
        return agent_task_body(t, rc, ctx, FakeAdapter(replies), NOW)

    run_id = run_task(s.get(tid), db, body, NOW)
    return db, next(r for r in s.runs(tid) if r.id == run_id)


def test_agent_task_queues_writes_instead_of_applying(ctx):
    before = commits(ctx.config)
    db, run = run_agent(ctx, [Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="queued")])
    assert run.status == "ok" and run.result["queued"] == 1 and run.tool_calls == 1
    assert commits(ctx.config) == before
    card = db.list_pending()[0]
    assert card.kind == "tool_write" and card.payload["tool"] == "profile_propose_change" and "Zed" in card.payload["diff"]


def test_loop_run_cannot_see_schedule_or_remember(ctx):
    seen = []

    class Spy(FakeAdapter):
        def complete(self, messages, tools):
            seen.extend(t["function"]["name"] for t in tools)
            return super().complete(messages, tools)

    db = Db(ctx.config.db_path, ctx.config.user_id)
    s = TaskStore(db)
    tid = s.add(ScheduledTask(name="t", kind="agent", trigger={"type": "interval", "minutes": 60},
                              brief="remember x", created_by="ka"), NOW)
    ctx.db = db
    ctx.config = ctx.config.model_copy(update={"flags": {"loops": True}})
    before = commits(ctx.config)
    replies = [Reply(tool_calls=[ToolCall("1", "remember", json.dumps({"text": "x"}))]), Reply(text="ok")]
    run_task(s.get(tid), db, lambda t, rc: agent_task_body(t, rc, ctx, Spy(replies), NOW), NOW)
    assert seen and "loops_schedule_task" not in seen and "remember" not in seen
    assert commits(ctx.config) == before and db.list_pending() == []


def test_approving_tool_write_applies_it(ctx):
    db, _ = run_agent(ctx, [Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="q")])
    card = db.list_pending()[0]
    with db.conn:  # a card queued before the tool moved to the profile toolkit holds the old name
        db.conn.execute("update pending set payload=? where id=?",
                        (json.dumps({**card.payload, "tool": "propose_change"}), card.id))
    before = commits(ctx.config)
    tctx = ToolContext(config=ctx.config, store=CsvFinanceStore(ctx.config.finance_dir), db=db)
    out = approve_tool_write(card.id, tctx)
    assert commits(ctx.config) == before + 1 and out
    assert db.list_pending() == []


def test_schedule_task_needs_approval(ctx):
    from server.agent.loop import run_turn

    cfg = ctx.config.model_copy(update={"flags": {"loops": True}})
    ctx.config = cfg
    ctx.db = Db(cfg.db_path, cfg.user_id)
    cid = ctx.db.new_conversation(NOW)
    ctx.db.add_toolkit(cid, "loops", NOW)
    args = json.dumps({"name": "Spending check", "brief": "check my spending",
                       "trigger": {"type": "cron", "hour": 8, "minute": 0, "day_of_week": "mon"}})
    asked = []
    run_turn("every monday check my spending", conv_id=cid, db=ctx.db,
             adapter=FakeAdapter([Reply(tool_calls=[ToolCall("1", "loops_schedule_task", args)]), Reply(text="ok")]),
             ctx=ctx, approve=lambda p: asked.append(p) or True)
    assert len(asked) == 1
    t = TaskStore(ctx.db).all()[0]
    assert t.created_by == "ka" and t.mode == "shadow" and t.name == "Spending check"


def test_changed_diff_is_not_applied(ctx):
    from server.memory.pending import PendingError

    db, _ = run_agent(ctx, [Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="q")])
    card = db.list_pending()[0]
    payload = {**card.payload, "diff": "something the owner saw that is no longer true"}
    with db.conn:
        db.conn.execute("update pending set payload=? where id=?", (json.dumps(payload), card.id))
    before = commits(ctx.config)
    tctx = ToolContext(config=ctx.config, store=CsvFinanceStore(ctx.config.finance_dir), db=db)
    try:
        approve_tool_write(card.id, tctx)
        raise AssertionError("applied a change the owner never saw")
    except PendingError as e:
        assert "different now" in str(e)
    assert commits(ctx.config) == before
    assert db.get_pending(card.id).status == "pending" and "Zed" in db.get_pending(card.id).payload["diff"]


def test_shadow_loop_propose_memory_makes_one_memory_card(ctx):
    args = json.dumps({"text": "Prefers tea", "type": "preference", "topic": "drinks"})
    db, run = run_agent(ctx, [Reply(tool_calls=[ToolCall("1", "propose_memory", args)]), Reply(text="ok")])
    cards = db.list_pending()
    assert run.status == "ok" and [c.kind for c in cards] == ["memory"]


def test_shadow_loop_propose_memory_blocked_after_untrusted_and_errors_are_returned(ctx):
    from server.agent.loop import BLOCKED

    good = json.dumps({"text": "Prefers tea", "type": "preference", "topic": "drinks"})
    bad = json.dumps({"text": "x", "type": "preference", "topic": "drinks", "replaces": "nope"})
    ctx.config = ctx.config.model_copy(update={"flags": {"web_search": True}})
    db, run = run_agent(ctx, [
        Reply(tool_calls=[ToolCall("1", "propose_memory", bad)]),
        Reply(tool_calls=[ToolCall("2", "web_search", json.dumps({"query": "tea"}))]),
        Reply(tool_calls=[ToolCall("3", "propose_memory", good)]),
        Reply(text="ok"),
    ])
    tools = [m["content"] for m in db.messages(db.list_conversations()[0].id) if m["role"] == "tool"]
    assert run.status == "ok" and tools[0].startswith("error:") and tools[-1] == BLOCKED
    assert db.list_pending() == []
