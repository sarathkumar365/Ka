from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from server.store.db import Attachment, Db

NOW = datetime(2031, 4, 5, 12, 0)


def att(att_id: str, at: datetime = NOW, statement: bool = False) -> Attachment:
    return Attachment(
        id=att_id, conversation_id=None, kind="document", name="a.pdf", mime="application/pdf",
        size=10, path=f"{att_id}.pdf", chars=5, parts=1, page_images=0, statement=statement,
        created_at=at.isoformat(),
    )  # fmt: skip


def test_bind_refuses_foreign_and_rebound(tmp_path):
    a, b = Db(tmp_path / "k.db", "avery"), Db(tmp_path / "k.db", "blake")
    c1, c2 = a.new_conversation(NOW), a.new_conversation(NOW)
    a.add_attachment(att("A-1"))
    assert [x.id for x in a.bind_attachments(["A-1"], c1)] == ["A-1"]
    assert a.bind_attachments(["A-1"], c1)  # same conversation again: fine
    with pytest.raises(KeyError):
        a.bind_attachments(["A-1"], c2)
    with pytest.raises(KeyError):
        b.bind_attachments(["A-1"], c1)
    assert b.get_attachment("A-1") is None
    assert a.get_attachment("A-1") == replace(att("A-1"), conversation_id=c1)
    assert [x.id for x in a.attachments_in(c1)] == ["A-1"]


def test_binding_statement_marks_private(tmp_path):
    a = Db(tmp_path / "k.db", "avery")
    c = a.new_conversation(NOW)
    a.add_attachment(att("A-2", statement=True))
    a.bind_attachments(["A-2"], c)
    assert a.is_private(c)


def test_stale_unbound_deleted_only(tmp_path):
    a = Db(tmp_path / "k.db", "avery")
    c = a.new_conversation(NOW)
    old = NOW - timedelta(days=2)
    a.add_attachment(att("A-old", old))
    a.add_attachment(att("A-bound", old))
    a.add_attachment(att("A-new", NOW))
    a.bind_attachments(["A-bound"], c)
    assert a.delete_stale_unbound(NOW - timedelta(days=1)) == ["A-old.pdf"]
    assert a.get_attachment("A-old") is None
    assert a.get_attachment("A-bound") and a.get_attachment("A-new")


def test_chat_with_attachment_hides_content_and_bind_does_not_steal(tmp_path):
    a = Db(tmp_path / "k.db", "avery")
    c1, c2 = a.new_conversation(NOW), a.new_conversation(NOW)
    a.add_attachment(att("A-3"))
    assert not a.hides_content(c1)
    a.bind_attachments(["A-3"], c1)
    assert a.hides_content(c1) and not a.is_private(c1)
    mid = a.add_message(c1, {"role": "assistant", "content": "ok"}, NOW)
    a.set_feedback(mid, "down", "net is 4100", NOW)
    assert a.current_feedback(mid)[3] is True  # the rating note stays out of Langfuse
    # a request that checked before c1 bound it must not move it to c2
    real = a.get_attachment
    a.get_attachment = lambda i: replace(real(i), conversation_id=None)
    with pytest.raises(KeyError):
        a.bind_attachments(["A-3"], c2)
    a.get_attachment = real
    assert a.get_attachment("A-3").conversation_id == c1
