import sqlite3
from datetime import datetime

import pytest

from server.store.db import Db
from server.store.migrations import migrate
from tests.store.old_schema import OLD_SCHEMA

NOW = datetime(2031, 4, 5, 12, 0)


def test_old_schema_upgrades(tmp_path):
    path = tmp_path / "ka.db"
    old = sqlite3.connect(path)
    old.executescript(OLD_SCHEMA)
    old.commit()
    old.close()
    assert Db(path, "avery").list_conversations() == []


def test_db_needs_a_user(tmp_path):
    with pytest.raises(ValueError, match="Db needs a user"):
        Db(tmp_path / "k.db", "")


def test_rows_are_scoped_to_their_user(tmp_path):
    a, b = Db(tmp_path / "k.db", "avery"), Db(tmp_path / "k.db", "blake")
    a.add_pending("memory", {"text": "x"}, None, NOW, "x")
    a.set_state("drive_seen", "[1]")
    cid = a.new_conversation(NOW)
    a.add_message(cid, {"role": "user", "content": "secret plan"}, NOW)
    assert b.list_pending() == [] and b.get_state("drive_seen") is None
    assert b.search("secret") == [] and len(a.search("secret")) == 1
    assert not b.conversation_exists(cid)


def test_migrate_is_idempotent(tmp_path):
    conn = sqlite3.connect(tmp_path / "k.db")
    assert migrate(conn) == migrate(conn)


def test_server_code_always_names_the_user():
    """A Db opened without a user writes rows as the test default user."""
    import re
    from pathlib import Path

    root = Path(__file__).parents[2] / "server"
    bad = [
        f"{p.relative_to(root)}:{n}"
        for p in root.rglob("*.py")
        for n, line in enumerate(p.read_text().splitlines(), 1)
        if re.search(r"\bDb\((?!.*user)", line) and "class Db" not in line
    ]
    assert bad == []


def test_version_8_gains_superseded_and_keeps_rows(tmp_path):
    from server.store.migrations import STEPS

    path = tmp_path / "k.db"
    conn = sqlite3.connect(path)
    for n, step in enumerate(STEPS[:8], start=1):
        step(conn)
        conn.execute(f"pragma user_version = {n}")
    conn.commit()
    cols = [r[1] for r in conn.execute("pragma table_info(messages)")]
    assert "superseded_at" not in cols
    conn.execute(
        "insert into conversations (id, started_at, user_id) values ('C-1', '2031-04-05', 'avery')"
    )
    conn.execute(
        "insert into messages (conversation_id, role, body, at, user_id)"
        " values ('C-1', 'user', '{\"role\": \"user\", \"content\": \"kept\"}', '2031-04-05', 'avery')"
    )
    conn.commit()
    conn.close()
    db = Db(path, "avery")
    assert "superseded_at" in [r[1] for r in db.conn.execute("pragma table_info(messages)")]
    assert [m["content"] for m in db.messages("C-1")] == ["kept"]
