import json
from datetime import UTC, date, datetime, timedelta

import pytest

from server.agent.adapters import FakeAdapter
from server.agent.core import AdapterError, Reply
from server.integrations.data_repo.loader import load_data
from server.memory.extract import LOG_DAYS, MAX_UNREADABLE, extract_memories
from server.store.db import Db, ExtractionLogRow
from tests.conftest import FIXTURE

NOW = datetime(2031, 4, 5, 22, 0, tzinfo=UTC)
DAY = date(2031, 4, 5)


def conversation(db, tool_name=None, tool_result=""):
    cid = db.new_conversation(NOW)
    db.add_message(cid, {"role": "user", "content": "I moved to Lisbon and I like tea"}, NOW)
    if tool_name:
        call = {"id": "t1", "type": "function", "function": {"name": tool_name, "arguments": "{}"}}
        db.add_message(cid, {"role": "assistant", "content": None, "tool_calls": [call]}, NOW)
        db.add_message(cid, {"role": "tool", "tool_call_id": "t1", "content": tool_result}, NOW)
    db.add_message(cid, {"role": "assistant", "content": "Noted."}, NOW)
    return cid


def reply(items):
    return Reply(text="Here you go:\n```json\n" + json.dumps(items) + "\n```")


def test_extract_queues_new_fact_and_skips_duplicates():
    db = Db(":memory:", "avery")
    cid = conversation(db)
    items = [
        {"type": "fact", "text": "Lives in Lisbon", "replaces": None},
        {"type": "preference", "text": "prefers remote roles", "replaces": None},
    ]
    result = extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([reply(items)]), NOW)
    assert (result.chats, result.found, result.queued, result.known, result.dropped) == (1, 2, 1, 1, 0)
    assert result.summary() == "1 chat read, 2 facts found: 1 queued, 1 already known"
    [item] = db.list_pending()
    assert item.payload["text"] == "Lives in Lisbon" and item.source == cid


def test_unreadable_reply_is_not_taken_as_no_facts():
    """A reply with no JSON array must not mark the chat done: the day is tried again."""
    db = Db(":memory:", "avery")
    conversation(db)
    adapter = FakeAdapter([Reply(text="sorry, no json")])
    with pytest.raises(AdapterError) as e:
        extract_memories(DAY, db, load_data(FIXTURE), adapter, NOW)
    assert "could not be read" in e.value.user_text
    assert db.list_pending() == [] and db.get_state(f"extraction_done:{DAY}") is None


def test_a_chat_that_stays_unreadable_lets_the_day_finish_after_two_retries():
    """An unreadable reply is a per-chat failure, not an outage: after the retry cap the chat
    counts as done so later days are not blocked; a real outage still stops the day."""
    db = Db(":memory:", "avery")
    cid = conversation(db)
    data = load_data(FIXTURE)
    for _ in range(MAX_UNREADABLE - 1):  # the first try and the first retry: the day is tried again
        with pytest.raises(AdapterError):
            extract_memories(DAY, db, data, FakeAdapter([Reply(text="sorry, no json")]), NOW)
    result = extract_memories(DAY, db, data, FakeAdapter([Reply(text="still no json")]), NOW)
    assert result.unreadable == 1 and "1 chat given up (reply unreadable)" in result.summary()
    assert json.loads(db.get_state(f"extraction_done:{DAY}")) == [cid]
    assert [r.status for r in db.extraction_log(DAY)] == ["unreadable"] * MAX_UNREADABLE
    later = FakeAdapter([])
    extract_memories(DAY, db, data, later, NOW)  # done: no model call spent on it again
    assert later.calls == []
    other = conversation(db)  # a real outage is not counted against the cap: it still stops
    class Down:
        def complete(self, messages, tools, tool_choice=None):
            raise AdapterError("provider down")

    with pytest.raises(AdapterError) as e:
        extract_memories(DAY, db, data, Down(), NOW)
    assert "unavailable" in e.value.user_text and other not in json.loads(db.get_state(f"extraction_done:{DAY}"))


def test_a_finished_run_prunes_log_rows_older_than_the_window():
    db = Db(":memory:", "avery")
    old, kept = DAY - timedelta(days=LOG_DAYS + 1), DAY - timedelta(days=LOG_DAYS)
    for day in (old, kept):
        db.add_extraction_log(day, NOW, ExtractionLogRow("c", NOW.isoformat(), "ok", "", "[]", 0, 0, 0, 0))
    for day in (old, kept):
        db.set_state(f"extraction_done:{day}", "[]")
        db.set_state(f"extraction_unreadable:{day}", "{}")
    extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([]), NOW)  # no chats that day
    assert db.extraction_log(old) == [] and len(db.extraction_log(kept)) == 1
    # the per-day state goes with the log, so app_state does not grow by a row a day forever
    assert db.get_state(f"extraction_done:{old}") is None and db.get_state(f"extraction_unreadable:{old}") is None
    assert db.get_state(f"extraction_done:{kept}") == "[]"


def test_a_back_dated_run_keeps_its_own_log():
    """`ka extract --date` for a day past the window must not delete the rows it just wrote."""
    db = Db(":memory:", "avery")
    day = DAY - timedelta(days=LOG_DAYS + 5)
    asked = datetime.combine(day, NOW.time(), tzinfo=UTC)
    cid = db.new_conversation(asked)
    db.add_message(cid, {"role": "user", "content": "I like tea"}, asked)
    extract_memories(day, db, load_data(FIXTURE), FakeAdapter([Reply(text="[]")]), NOW)
    assert len(db.extraction_log(day)) == 1


def test_empty_array_is_recorded_as_no_facts():
    db = Db(":memory:", "avery")
    cid = conversation(db)
    result = extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([Reply(text="[]")]), NOW)
    assert result.summary() == "1 chat read, 0 facts found"
    assert json.loads(db.get_state(f"extraction_done:{DAY}")) == [cid]


def test_every_chat_keeps_what_went_in_and_came_out():
    """With no tracing, zero facts must still be checkable: the sent text and the raw reply."""
    db = Db(":memory:", "avery")
    cid = conversation(db)
    with pytest.raises(AdapterError):
        extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([Reply(text="sorry, no json")]), NOW)
    extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([Reply(text="[]")]), NOW)
    runs = db.extraction_log(DAY)
    assert [(r.conversation_id, r.status, r.output) for r in runs] == [
        (cid, "unreadable", "sorry, no json"),
        (cid, "ok", "[]"),
    ]
    assert "I moved to Lisbon" in runs[0].input and runs[1].found == 0


def test_extract_never_sends_finance_tool_output():
    for tool in ("finance_search_transactions", "finance_import_statement"):
        db = Db(":memory:", "avery")
        conversation(db, tool, "SECRET-ROW Corner Cafe -4.50")
        adapter = FakeAdapter([reply([])])
        extract_memories(DAY, db, load_data(FIXTURE), adapter, NOW)
        sent = json.dumps(adapter.calls)
        assert "SECRET-ROW" not in sent and "Lisbon" in sent


def test_extract_same_topic_queues_as_replacement():
    db = Db(":memory:", "avery")
    conversation(db)
    items = [{"topic": "work_style", "type": "preference", "text": "Prefers hybrid roles"}]
    extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([reply(items)]), NOW)
    assert db.list_pending()[0].payload["replaces"] == "M-0001"


def test_retry_skips_conversations_already_extracted(ctx):
    from datetime import date, datetime

    from server.agent.core import AdapterError, Reply
    from server.integrations.data_repo.loader import load_data
    from server.memory.extract import extract_memories
    from server.store.db import Db

    db = Db(":memory:", "avery")
    at = datetime(2031, 4, 9, 10, 0)
    a, b = db.new_conversation(at), db.new_conversation(at)
    for c in (a, b):
        db.add_message(c, {"role": "user", "content": "hello"}, at)

    class Flaky:
        def __init__(self, fail_on):
            self.calls, self.fail_on = 0, fail_on

        def complete(self, messages, tools, tool_choice=None):
            self.calls += 1
            if self.calls in self.fail_on:
                raise AdapterError("timeout")
            return Reply(text="[]")

    first = Flaky({2})
    data = load_data(ctx.config.data_repo)
    try:
        extract_memories(date(2031, 4, 9), db, data, first, at)
    except AdapterError:
        pass
    second = Flaky(set())
    extract_memories(date(2031, 4, 9), db, data, second, at)
    assert second.calls == 1


def test_private_conversation_number_guard(ctx):
    from datetime import date, datetime

    from server.agent.core import Reply
    from server.integrations.data_repo.loader import load_data
    from server.memory.extract import extract_memories
    from server.store.db import Db

    db = Db(":memory:", "avery")
    at = datetime(2031, 4, 9, 10, 0)
    cid = db.new_conversation(at)
    db.add_message(cid, {"role": "user", "content": "what did I spend"}, at)
    db.mark_private(cid)

    class Count:
        def __init__(self):
            self.calls = 0

        def complete(self, messages, tools, tool_choice=None):
            self.calls += 1
            return Reply(
                text='[{"type": "fact", "text": "Pays 2100 a month rent"},'
                ' {"type": "fact", "text": "Prefers the credit union"}]'
            )

    model = Count()
    data = load_data(ctx.config.data_repo)
    result = extract_memories(date(2031, 4, 9), db, data, model, at)
    n = result.queued
    assert model.calls == 1  # one extraction model for every chat; the marker drives the guard
    assert n == 1  # the item with a number from a private chat is dropped


def test_transcript_has_only_owner_messages():  # E-004
    from server.memory.extract import _transcript

    call = {"id": "t1", "type": "function", "function": {"name": "get_profile", "arguments": "{}"}}
    messages = [
        {"role": "user", "content": "I moved to Lisbon"},
        {"role": "assistant", "content": "you seem to enjoy hiking"},
        {"role": "assistant", "content": None, "tool_calls": [call]},
        {"role": "tool", "tool_call_id": "t1", "content": "city: Porto"},
    ]
    out = _transcript(messages)
    assert "Lisbon" in out and "hiking" not in out and "tool:" not in out and "Porto" not in out


def test_extract_passes_topic_and_drops_bad_topic():
    db = Db(":memory:", "avery")
    conversation(db)
    items = [
        {"topic": "home_city", "type": "fact", "text": "Lives in Lisbon"},
        {"topic": "Bad Topic!", "type": "fact", "text": "Likes tea"},
    ]
    result = extract_memories(DAY, db, load_data(FIXTURE), FakeAdapter([reply(items)]), NOW)
    assert result.queued == 1
    [item] = db.list_pending()
    assert item.payload["topic"] == "home_city"


def test_schedule_uses_config_hours(ctx):
    from server.config import Config
    from server.scheduler import nightly_job

    cfg = Config(data_repo=".", extraction={"every_hours": 6})
    job = nightly_job(cfg, lambda: object())
    assert job.trigger == {"trigger": "interval", "hours": 6}
    assert nightly_job(ctx.config, lambda: object()).trigger["hours"] == 1


def test_extract_replaces_topicless_entry():
    data = load_data(FIXTURE)
    data.memory.entries[0] = data.memory.entries[0].model_copy(update={"topic": None})
    assert data.memory.entries[0].topic is None
    db = Db(":memory:", "avery")
    conversation(db)
    items = [
        {"topic": "work_style", "type": "preference", "text": "Prefers hybrid", "replaces": "M-0001"}
    ]
    extract_memories(DAY, db, data, FakeAdapter([reply(items)]), NOW)
    [card] = db.list_pending()
    assert card.payload["replaces"] == "M-0001" and card.payload["topic"] == "work_style"
