import pytest
from pydantic import ValidationError

from server.agent.tools import ToolError, run_tool
from server.integrations.data_repo.loader import load_data
from server.integrations.data_repo.schemas.memory import MemoryFile
from tests.conftest import git


def entry(id, text, topic="career"):
    e = {"id": id, "type": "fact", "text": text, "created": "2031-01-01", "updated": "2031-01-01"}
    return {**e, "topic": topic} if topic else e


def test_remember_existing_topic_needs_replaces(ctx):
    with pytest.raises(ToolError) as e:
        run_tool("remember", {"topic": "work_style", "text": "x"}, ctx)
    assert "M-0001" in str(e.value) and "Prefers remote roles" in str(e.value)


def test_remember_rewrites_topic_in_place(ctx):
    run_tool("remember", {"topic": "work_style", "text": "new", "replaces": "M-0001"}, ctx)
    mem = load_data(ctx.config.data_repo).memory
    by_id = {e.id: e for e in mem.entries}
    active = [e for e in mem.entries if e.status == "active" and e.topic == "work_style"]
    assert [e.text for e in active] == ["new"]
    assert by_id["M-0001"].status == "retired" and by_id["M-0001"].replaced_by == active[0].id


def test_entries_without_topic_still_load():
    mem = MemoryFile(entries=[entry("M-0001", "old", topic=None), entry("M-0002", "new")])
    assert list(mem.active_by_topic()) == ["career"]


def test_two_active_entries_same_topic_rejected():
    with pytest.raises(ValidationError):
        MemoryFile(entries=[entry("M-0001", "a"), entry("M-0002", "b")])


def test_inferred_fact_on_existing_topic_replaces_it_on_approval(ctx):
    from datetime import UTC, date, datetime

    from server.memory.pending import approve_pending, queue_memory
    from server.store.db import Db

    repo, db = ctx.config.data_repo, Db(":memory:", "avery")
    queued = queue_memory(
        db, load_data(repo), "Prefers hybrid", "preference", None, "C-1",
        datetime(2031, 4, 5, tzinfo=UTC), topic="work_style",
    )  # fmt: skip
    assert db.get_pending(queued["pending_id"]).payload["replaces"] == "M-0001"
    approve_pending(queued["pending_id"], repo, db, date(2031, 4, 5))
    assert load_data(repo).memory.active_by_topic()["work_style"].text == "Prefers hybrid"


def test_remember_adopts_an_untopiced_entry(ctx):
    path = ctx.config.data_repo / "memory/core.yaml"
    path.write_text(path.read_text().replace("topic: work_style, ", ""))
    git(ctx.config.data_repo, "commit", "-qam", "drop topic")
    run_tool("remember", {"topic": "work_style", "text": "hybrid", "replaces": "M-0001"}, ctx)
    mem = load_data(ctx.config.data_repo).memory
    assert mem.active_by_topic()["work_style"].text == "hybrid"
    assert next(e for e in mem.entries if e.id == "M-0001").status == "retired"


def test_card_without_topic_inherits_it_and_conflicting_replaces_is_refused(ctx):
    from datetime import UTC, date, datetime

    from server.memory.pending import PendingError, approve_pending, queue_memory
    from server.store.db import Db

    repo, db = ctx.config.data_repo, Db(":memory:", "avery")
    now = datetime(2031, 4, 5, tzinfo=UTC)
    queued = queue_memory(db, load_data(repo), "Prefers hybrid", "preference", "M-0001", "C-1", now)
    approve_pending(queued["pending_id"], repo, db, date(2031, 4, 5))
    assert load_data(repo).memory.active_by_topic()["work_style"].text == "Prefers hybrid"
    run_tool("remember", {"topic": "pets", "text": "has a dog"}, ctx)  # M-0003
    with pytest.raises(PendingError, match="held by"):
        queue_memory(db, load_data(repo), "Other", "fact", "M-0003", "C-1", now, topic="work_style")


def test_remember_refuses_a_side_topic_of_a_core_topic(ctx):
    run_tool("remember", {"topic": "career", "text": "senior"}, ctx)
    with pytest.raises(ToolError) as e:
        run_tool("remember", {"topic": "career_level", "text": "mid-level"}, ctx)
    assert "topic='career'" in str(e.value)
