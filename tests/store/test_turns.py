from dataclasses import replace
from datetime import datetime

import pytest

from server.store.db import Db, DuplicateMessage, TooManyTurns, TurnBusy
from tests.store.test_attachments import att

NOW = datetime(2026, 12, 17, 10, 0)


def _count(db: Db, table: str) -> int:
    return db.conn.execute(f"select count(*) from {table}").fetchone()[0]


def test_turn_claim_is_all_or_nothing(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    other = db.new_conversation(NOW)
    db.add_attachment(replace(att("A-1"), conversation_id=other))  # already in another chat
    with pytest.raises(KeyError):
        db.start_turn(None, {"role": "user", "content": "hi"}, "c1", ["A-1"], NOW, 2)
    assert (_count(db, "conversations"), _count(db, "messages"), _count(db, "turns")) == (1, 0, 0)

    db.add_attachment(att("A-2"))
    cid, mid = db.start_turn(None, {"role": "user", "content": "hi"}, "c2", ["A-2"], NOW, 2)
    assert db.messages(cid)[0]["content"] == "hi"
    assert db.get_attachment("A-2").conversation_id == cid
    row = db.conn.execute("select message_id from attachments where id='A-2'").fetchone()
    assert row[0] == mid
    with pytest.raises(TurnBusy):
        db.start_turn(cid, {"role": "user", "content": "again"}, "c3", [], NOW, 2)
    with pytest.raises(DuplicateMessage):
        db.start_turn(None, {"role": "user", "content": "hi"}, "c2", [], NOW, 2)
    db.start_turn(None, {"role": "user", "content": "b"}, "c4", [], NOW, 2)
    with pytest.raises(TooManyTurns):
        db.start_turn(None, {"role": "user", "content": "c"}, "c5", [], NOW, 2)
    db.end_turn(cid)
    db.start_turn(cid, {"role": "user", "content": "again"}, "c6", [], NOW, 2)  # free again
    assert Db.system(tmp_path / "ka.db").clear_turns() == 2


def test_edit_supersedes_the_message_and_everything_after(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, m1 = db.start_turn(None, {"role": "user", "content": "one"}, "c1", [], NOW, 2)
    db.add_message(cid, {"role": "assistant", "content": "a1"}, NOW)
    db.end_turn(cid)
    _, m2 = db.start_turn(cid, {"role": "user", "content": "two"}, "c2", [], NOW, 2)
    db.add_message(cid, {"role": "assistant", "content": "a2"}, NOW)
    db.end_turn(cid)
    msg = {"role": "user", "content": "two, fixed"}
    _, m3 = db.start_turn(cid, msg, "c3", [], NOW, 2, edit_of=m2)
    assert [m["content"] for m in db.messages(cid)] == ["one", "a1", "two, fixed"]
    assert db.user_ids(cid) == [m1, m3]
    assert len(db.assistant_ids(cid)) == 1
    assert db.search("two")[0].message_id == m3
    assert len(db.search("two")) == 1


def test_bad_edit_changes_nothing(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, _ = db.start_turn(None, {"role": "user", "content": "one"}, "c1", [], NOW, 2)
    a = db.add_message(cid, {"role": "assistant", "content": "a1"}, NOW)
    db.end_turn(cid)
    other, o1 = db.start_turn(None, {"role": "user", "content": "x"}, "c9", [], NOW, 2)
    db.end_turn(other)
    u2 = Db(tmp_path / "ka.db", "u2")
    theirs, t1 = u2.start_turn(None, {"role": "user", "content": "t"}, "c2", [], NOW, 2)
    u2.end_turn(theirs)
    for bad in (a, o1, t1, 99999):
        with pytest.raises(KeyError):
            db.start_turn(cid, {"role": "user", "content": "new"}, None, [], NOW, 2, edit_of=bad)
    assert [m["content"] for m in db.messages(cid)] == ["one", "a1"]
    assert _count(db, "turns") == 0
    assert [m["content"] for m in u2.messages(theirs)] == ["t"]


def test_edit_while_a_turn_runs_is_busy_and_supersedes_nothing(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, m1 = db.start_turn(None, {"role": "user", "content": "one"}, "c1", [], NOW, 2)
    with pytest.raises(TurnBusy):
        db.start_turn(cid, {"role": "user", "content": "new"}, None, [], NOW, 2, edit_of=m1)
    assert [m["content"] for m in db.messages(cid)] == ["one"]
