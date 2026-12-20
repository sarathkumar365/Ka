import dataclasses
import json
from datetime import datetime

import pytest

from server.agent.adapters import FakeAdapter
from server.agent.core import FINAL_NOTE, MAX_STEPS, AdapterError, PendingWrite, Reply, ToolCall
from server.agent.tools import REGISTRY
from server.agent.turn import run_turn
from server.store.db import Db
from tests.conftest import git

NOW = lambda: datetime(2031, 4, 5, 12, 0)


def call(name, args="{}", id="c1"):
    return ToolCall(id, name, args)


def ask(ctx, replies, approve=lambda p: True, text="hi"):
    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    ctx.db.add_toolkit(cid, "profile", NOW())
    adapter = FakeAdapter(replies)
    answer = run_turn(
        text, conv_id=cid, db=ctx.db, adapter=adapter, ctx=ctx, approve=approve, now=NOW
    )
    return answer, ctx.db.messages(cid), adapter


def tool_texts(msgs):
    return [m["content"] for m in msgs if m["role"] == "tool"]


def test_answers_after_tool_round_trip(ctx):
    answer, msgs, adapter = ask(
        ctx, [Reply(tool_calls=[call("profile_get")]), Reply(text="You are Avery Quinn.")]
    )
    assert answer == "You are Avery Quinn."
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant"]
    assert "Avery Quinn" in msgs[2]["content"]
    assert adapter.calls[0][0]["role"] == "system"
    assert all(m["role"] != "system" for m in msgs)


def test_turn_sends_current_time_not_stored(ctx):
    _, msgs, adapter = ask(ctx, [Reply(text="ok")], text="what day is it")
    last_user = [m for m in adapter.calls[0] if m["role"] == "user"][-1]["content"]
    assert last_user.startswith("[Now: ") and last_user.endswith("what day is it")
    assert msgs[-2]["content"] == "what day is it"
    assert "[Now: " not in adapter.calls[0][0]["content"]


def test_system_prompt_lists_enabled_tools_only(ctx):
    ctx.config = ctx.config.model_copy(update={"flags": {"web_search": False}})
    _, _, adapter = ask(ctx, [Reply(text="hi")])
    system = adapter.calls[0][0]["content"]
    assert "Always-on tools:" in system and "load_toolkit" in system
    assert "web_search" not in system


def test_unknown_tool_bad_json_and_invalid_args_are_fed_back(ctx):
    bad = [
        call("no_such_tool", id="a"),
        call("profile_get", "{not json", id="b"),
        call("profile_search", '{"limit": "many"}', id="c"),
    ]
    answer, msgs, _ = ask(ctx, [Reply(tool_calls=bad), Reply(text="done")])
    texts = tool_texts(msgs)
    assert answer == "done"
    assert texts[0].startswith("error: unknown tool")
    assert texts[1].startswith("invalid JSON")
    assert texts[2].startswith("error: invalid arguments")


def test_spent_tool_budget_ends_with_the_models_answer(ctx):
    pair = lambda i: [call("profile_get", id=f"a{i}"), call("profile_get", id=f"b{i}")]
    greedy = [Reply(tool_calls=pair(i)) for i in range(MAX_STEPS + 1)]
    answer, msgs, adapter = ask(ctx, [*greedy, Reply(text="From your profile: Avery Quinn.")])
    texts = tool_texts(msgs)
    assert answer == "From your profile: Avery Quinn."
    assert msgs[-1] == {**msgs[-1], "role": "assistant", "content": answer}
    assert len([t for t in texts if "Avery Quinn" in t]) == 2 * MAX_STEPS
    assert adapter.tools[-1] == adapter.tools[0] and adapter.tool_choices[-1] == "none"
    assert adapter.calls[-1][-1] == {"role": "user", "content": FINAL_NOTE}


def test_declined_write_changes_nothing_and_model_is_told(ctx):
    repo = ctx.config.data_repo
    before = git(repo, "rev-list", "--count", "HEAD")
    patch = json.dumps(
        {"target": "account", "op": "update", "key": "A-01", "fields": {"label": "X"}}
    )
    _, msgs, _ = ask(
        ctx,
        [Reply(tool_calls=[call("profile_propose_change", patch)]), Reply(text="ok, not changed")],
        approve=lambda p: False,
    )
    assert "declined" in tool_texts(msgs)[0]
    assert git(repo, "rev-list", "--count", "HEAD") == before


def test_approved_write_that_fails_is_reported_not_raised(ctx):
    repo = ctx.config.data_repo
    patch = json.dumps(
        {"target": "account", "op": "update", "key": "A-01", "fields": {"label": "X"}}
    )

    def approve_after_hand_edit(p):
        (repo / "accounts.yaml").write_text((repo / "accounts.yaml").read_text() + "# edit\n")
        return True

    _, msgs, _ = ask(
        ctx,
        [Reply(tool_calls=[call("profile_propose_change", patch)]), Reply(text="could not save")],
        approve=approve_after_hand_edit,
    )
    assert tool_texts(msgs)[0].startswith("failed:")


def test_approved_write_that_crashes_is_reported_not_raised(ctx, monkeypatch):
    def boom():
        raise RuntimeError("boom")

    crashing = dataclasses.replace(
        REGISTRY["profile_propose_change"], fn=lambda a, c: PendingWrite("s", "d", boom)
    )
    monkeypatch.setitem(REGISTRY, "profile_propose_change", crashing)
    patch = json.dumps(
        {"target": "account", "op": "update", "key": "A-01", "fields": {"label": "X"}}
    )
    answer, msgs, _ = ask(
        ctx,
        [Reply(tool_calls=[call("profile_propose_change", patch)]), Reply(text="could not save")],
    )
    assert tool_texts(msgs) == ["error: RuntimeError: boom"]
    assert answer == "could not save"


def test_adapter_error_leaves_user_message_saved(ctx):
    class Down:
        def complete(self, messages, tools, tool_choice=None):
            raise AdapterError("model unavailable after retries")

    ctx.db = Db(":memory:", "avery")
    cid = ctx.db.new_conversation(NOW())
    with pytest.raises(AdapterError):
        run_turn(
            "hello",
            conv_id=cid,
            db=ctx.db,
            adapter=Down(),
            ctx=ctx,
            approve=lambda p: True,
            now=NOW,
        )
    assert [m["content"] for m in ctx.db.messages(cid)] == ["hello"]


def test_empty_model_answer_is_saved_as_non_empty_text(ctx):
    answer, msgs, _ = ask(ctx, [Reply(text=None)])
    assert answer and msgs[-1]["content"] == answer


def test_remember_saves_a_stated_fact_without_the_word_remember(ctx):
    args = json.dumps({"topic": "career", "text": "mid-level developer"})
    _, msgs, _ = ask(ctx, [Reply(tool_calls=[call("remember", args)]), Reply(text="ok")],
                     text="I'm not senior, I'm mid-level.")  # fmt: skip
    assert "commit" in tool_texts(msgs)[0]


def _turn_in(ctx, db, cid, adapter, text="spend?"):
    db.add_toolkit(cid, "profile", NOW())
    return run_turn(
        text, conv_id=cid, db=db, adapter=adapter, ctx=ctx, approve=lambda p: True, now=NOW
    )


def test_finance_tool_marks_the_chat_private_on_the_same_model(ctx, tmp_path):
    db = Db(tmp_path / "k.db", "avery")
    cid = db.new_conversation(NOW())
    db.add_toolkit(cid, "finance", NOW())  # loaded, so finance_coverage really runs
    chat = FakeAdapter([Reply(tool_calls=[call("finance_coverage")]), Reply(text="You spent 10.")])
    assert _turn_in(ctx, db, cid, chat) == "You spent 10."
    assert len(chat.calls) == 2 and Db(tmp_path / "k.db", "avery").is_private(cid)


def test_search_hit_from_private_chat_marks_caller_private(ctx, tmp_path):
    db = Db(tmp_path / "k.db", "avery")
    a = db.new_conversation(NOW())
    db.add_message(a, {"role": "assistant", "content": "groceries cost 812.40"}, NOW())
    db.mark_private(a)
    b = db.new_conversation(NOW())
    chat = FakeAdapter(
        [Reply(tool_calls=[call("profile_search_conversations", '{"query": "groceries"}')]),
         Reply(text="ok")]
    )  # fmt: skip
    _turn_in(ctx, db, b, chat, "groceries?")
    assert db.is_private(b)


def test_search_hit_in_finance_files_marks_private(ctx, tmp_path):
    db = Db(tmp_path / "k.db", "avery")
    cid = db.new_conversation(NOW())
    chat = FakeAdapter([Reply(tool_calls=[call("profile_search", '{"query": "corner"}')]), Reply(text="ok")])
    _turn_in(ctx, db, cid, chat, "corner?")
    assert db.is_private(cid)


def test_plain_search_stays_unmarked(ctx, tmp_path):
    db = Db(tmp_path / "k.db", "avery")
    cid = db.new_conversation(NOW())
    chat = FakeAdapter(
        [Reply(tool_calls=[call("profile_search", '{"query": "react"}')]), Reply(text="H-003")]
    )
    _turn_in(ctx, db, cid, chat, "react?")
    assert not db.is_private(cid)
