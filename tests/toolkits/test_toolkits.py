from datetime import datetime

import pytest

from server.agent.adapters import FakeAdapter
from server.agent.core import Reply, ToolCall
from server.agent.loop import run_turn
from server.agent.tools import REGISTRY, registry
from server.agent.tools.registry import tool
from server.integrations.data_repo.schemas.common import KaModel
from server.store.db import Db
from server.toolkits import base
from server.toolkits.base import Manifest, manifests

NOW = lambda: datetime(2031, 4, 5, 12, 0)


class NoArgs(KaModel):
    pass


def call(name, args="{}", id="c1"):
    return ToolCall(id, name, args)


def ask_in(ctx, replies, conv=None, flags=None):
    if flags is not None:
        ctx.config = ctx.config.model_copy(update={"flags": flags})
    ctx.db = ctx.db or Db(":memory:", "avery")
    cid = conv or ctx.db.new_conversation(NOW())
    adapter = FakeAdapter(replies)
    run_turn("q", conv_id=cid, db=ctx.db, adapter=adapter, ctx=ctx, approve=lambda p: True, now=NOW)
    return cid, ctx.db.messages(cid), adapter


def names(adapter, i=0):
    return {t["function"]["name"] for t in adapter.tools[i]}


def test_prefix_and_approval_label_are_enforced():
    with pytest.raises(ValueError, match="prefix"):
        tool("search_x", "d", NoArgs, risk="safe", toolkit="finance")
    with pytest.raises(ValueError, match="risky"):
        tool("finance_y", "d", NoArgs, risk="safe", toolkit="finance", approval=True)


def test_chat_starts_with_core_tools_only(ctx):
    _, _, adapter = ask_in(ctx, [Reply(text="hi")])
    assert "load_toolkit" in names(adapter) and "finance_summary" not in names(adapter)


def test_unloaded_tool_is_refused(ctx):
    _, msgs, _ = ask_in(ctx, [Reply(tool_calls=[call("finance_summary")]), Reply(text="x")])
    assert [m["content"] for m in msgs if m["role"] == "tool"] == ["error: unknown tool: finance_summary"]


def test_loaded_toolkit_persists_for_the_chat(ctx):
    cid, msgs, _ = ask_in(ctx, [Reply(tool_calls=[call("load_toolkit", '{"name": "finance"}')]), Reply(text="ok")])
    assert "finance_coverage" in next(m for m in msgs if m["role"] == "tool")["content"]  # instructions came back
    _, _, adapter = ask_in(ctx, [Reply(text="again")], conv=cid)
    assert "finance_summary" in names(adapter)
    assert not ctx.db.is_private(cid)  # nothing private came back: finance memory is empty


def test_loading_finance_with_memory_makes_the_chat_private(ctx):
    ids = ctx.config.data_repo / "ids.yaml"
    ids.write_text(ids.read_text().replace("M: 2", "M: 3"))
    (ctx.config.data_repo / "memory" / "finance.yaml").write_text(
        "entries:\n  - {id: M-0002, type: fact, text: Salary lands on the 15th, created: '2031-04-01',"
        " updated: '2031-04-01', status: active}\n"
    )
    cid, _, _ = ask_in(ctx, [Reply(tool_calls=[call("load_toolkit", '{"name": "finance"}')]), Reply(text="ok")])
    assert ctx.db.is_private(cid)  # the finance memory just went into the history


def test_flag_off_hides_loaded_toolkit(ctx, monkeypatch):
    kits = {**manifests(), "kit": Manifest(name="kit", description="test kit", flag="movies")}
    monkeypatch.setattr(base, "manifests", lambda: kits)
    monkeypatch.setattr(registry, "REGISTRY", dict(REGISTRY))
    monkeypatch.setattr("server.agent.tools.REGISTRY", registry.REGISTRY)
    tool("kit_ping", "ping", NoArgs, risk="safe", toolkit="kit")(lambda a, c: "pong")
    cid, _, _ = ask_in(ctx, [Reply(tool_calls=[call("load_toolkit", '{"name": "kit"}')]), Reply(text="ok")],
                       flags={"movies": True})
    _, msgs, adapter = ask_in(ctx, [Reply(tool_calls=[call("kit_ping")]), Reply(text="x")], conv=cid,
                              flags={"movies": False})
    assert "kit_ping" not in names(adapter)
    assert [m["content"] for m in msgs if m["role"] == "tool"][-1] == "error: unknown tool: kit_ping"


def test_every_registered_tool_has_toolkit_and_risk():
    assert all(t.toolkit in manifests() and t.risk in ("safe", "risky") for t in REGISTRY.values())
    assert all(t.activity for t in REGISTRY.values())
    assert {t.name for t in REGISTRY.values() if t.risk == "risky"} >= {
        "profile_propose_change", "remember", "finance_import_statement"
    }


def test_core_is_small(ctx):
    from server.flags import FLAGS
    from server.toolkits.base import visible_tools

    cfg_all_on = ctx.config.model_copy(update={"flags": dict.fromkeys(FLAGS, True)})
    assert {t.name for t in visible_tools(cfg_all_on, [])} == {
        "web_search", "fetch_page", "remember", "propose_memory", "read_memory", "load_toolkit",
        "files_read", "files_search",
    }  # fmt: skip


def test_jobs_search_never_sends_profile(ctx, monkeypatch):
    from server.agent.tools import run_tool
    from server.web import providers
    from server.web.providers import SearchResult

    sent = []

    class Fake:
        name = "fake"

        def search(self, query, limit):
            sent.append(query)
            return [SearchResult(title="Dev", url="https://jobs.test/1", snippet="s", published=None, source="")]

    monkeypatch.setattr(providers, "providers_from_env", lambda env: ([Fake()], []))
    out = run_tool("jobs_find_postings", {"role": "Java developer", "location": "Toronto"}, ctx)
    assert sent == ["Java developer jobs in Toronto"]  # role and place only, nothing from the profile
    assert out["results"][0]["url"] == "https://jobs.test/1"


def test_jobs_search_in_a_private_chat_refuses_personal_terms(ctx, monkeypatch):
    from server.agent.tools import ToolError, run_tool
    from server.web import providers

    monkeypatch.setattr(providers, "providers_from_env", lambda env: (_ for _ in ()).throw(AssertionError("sent")))
    ctx.db = Db(":memory:", "avery")
    ctx.conversation_id = ctx.db.new_conversation(NOW())
    ctx.db.mark_private(ctx.conversation_id)
    for role in ("Everyday Chequing analyst", "developer 2233"):
        with pytest.raises(ToolError, match="looks personal"):
            run_tool("jobs_find_postings", {"role": role}, ctx)


def test_limit_10_is_capped():
    from server.toolkits.core.web import WebSearchArgs

    assert WebSearchArgs(query="ab", limit=10).limit == 5


def test_search_in_a_chat_with_an_attached_file_refuses_personal_terms(ctx, monkeypatch):
    from server.agent.tools import ToolError, run_tool
    from server.web import providers
    from tests.store.test_attachments import att

    monkeypatch.setattr(providers, "providers_from_env", lambda env: (_ for _ in ()).throw(AssertionError("sent")))
    ctx.db = Db(":memory:", "avery")
    ctx.conversation_id = ctx.db.new_conversation(NOW())
    ctx.db.add_attachment(att("A-9"))
    ctx.db.bind_attachments(["A-9"], ctx.conversation_id)
    with pytest.raises(ToolError, match="looks personal"):
        run_tool("jobs_find_postings", {"role": "developer net pay 4100"}, ctx)
