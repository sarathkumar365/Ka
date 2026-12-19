"""Ordered SQLite schema migrations, keyed by `pragma user_version`. Never edit a shipped step."""

import sqlite3
from collections.abc import Callable

BASE = """
create table if not exists conversations (id text primary key, started_at text not null);
create table if not exists messages (
    id integer primary key autoincrement,
    conversation_id text not null references conversations(id),
    role text not null, body text not null, at text not null
);
create index if not exists messages_conv on messages(conversation_id, id);
create virtual table if not exists message_fts using fts5(
    text, conversation_id unindexed, message_id unindexed, role unindexed, at unindexed
);
create table if not exists pending (
    id integer primary key autoincrement,
    kind text not null, payload text not null, source text, norm_key text,
    status text not null default 'pending', created_at text not null
);
create table if not exists private_conversations (id text primary key);
create table if not exists app_state (key text primary key, value text not null);
create table if not exists intake_jobs (
    id text primary key, kind text not null, status text not null,
    step text not null default '', message text not null default '',
    result text not null default '{}', created_at text not null
);
create table if not exists activity (
    id integer primary key autoincrement,
    at text not null, kind text not null, text text not null, conversation_id text
);
"""

USER_TABLES = (
    "conversations", "messages", "pending", "activity", "intake_jobs", "private_conversations",
)  # fmt: skip


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f"pragma table_info({table})")}


def _m1_users(conn: sqlite3.Connection) -> None:
    conn.executescript(BASE)
    for table in USER_TABLES:
        if "user_id" not in _columns(conn, table):
            conn.execute(f"alter table {table} add column user_id text not null default ''")
    if "user_id" not in _columns(conn, "app_state"):
        conn.executescript(
            """
            create table app_state_new (
                user_id text not null default '', key text not null, value text not null,
                primary key (user_id, key)
            );
            insert into app_state_new (user_id, key, value) select '', key, value from app_state;
            drop table app_state;
            alter table app_state_new rename to app_state;
            """
        )
    conn.executescript(
        """
        create index if not exists conversations_user on conversations(user_id);
        create index if not exists pending_user on pending(user_id, status);
        create table if not exists users (
            id text primary key, username text unique not null, password_hash text not null,
            created_at text not null, failed_logins integer not null default 0, locked_until text
        );
        create table if not exists sessions (
            token_hash text primary key, user_id text not null references users(id),
            created_at text not null, last_seen text not null,
            expires_at text not null, hard_expires_at text not null, user_agent text
        );
        create table if not exists conversation_toolkits (
            conversation_id text not null, toolkit text not null, loaded_at text not null,
            user_id text not null default '', primary key (conversation_id, toolkit)
        );
        """
    )


def _m2_loops(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        create table if not exists scheduled_tasks (
            id text primary key, user_id text not null, name text not null,
            kind text not null, builtin text, trigger text not null,
            brief text not null default '', toolkits text not null default '[]',
            checks text not null default '[]', limits text not null default '{}',
            mode text not null default 'shadow', status text not null default 'active',
            created_by text not null, created_at text not null, last_checkin text
        );
        create table if not exists task_runs (
            id integer primary key autoincrement, task_id text not null, user_id text not null,
            started_at text not null, finished_at text, status text not null,
            reason text not null default '', model_calls integer not null default 0,
            tool_calls integer not null default 0, cost_usd text not null default '0',
            result text not null default '{}'
        );
        create index if not exists task_runs_task on task_runs(task_id, id);
        create table if not exists task_writes (
            task_id text not null, write_key text not null, run_id integer not null,
            at text not null, user_id text not null default '',
            primary key (task_id, write_key)
        );
        """
    )


def _m3_fts_user(conn: sqlite3.Connection) -> None:
    """Search rows carry their account, so search never depends on ids being unique."""
    conn.executescript(
        """
        drop table if exists message_fts;
        create virtual table message_fts using fts5(
            text, conversation_id unindexed, message_id unindexed, role unindexed, at unindexed,
            user_id unindexed
        );
        insert into message_fts
            select json_extract(m.body, '$.content'), m.conversation_id, m.id, m.role, m.at,
                   c.user_id
            from messages m join conversations c on c.id = m.conversation_id
            where m.role in ('user', 'assistant')
              and json_type(m.body, '$.content') = 'text'
              and json_extract(m.body, '$.content') != '';
        """
    )


def _m4_feedback(conn: sqlite3.Connection) -> None:
    """Thumbs on Ka replies: the trace id lets a rating become a Langfuse score later."""
    if "trace_id" not in _columns(conn, "messages"):
        conn.execute("alter table messages add column trace_id text")
    conn.execute(
        """
        create table if not exists feedback (
            user_id text not null, message_id integer not null, conversation_id text not null,
            rating text not null check (rating in ('up', 'down')), note text,
            created text not null, updated text not null,
            primary key (user_id, message_id)
        )
        """
    )


def _m5_model_usage(conn: sqlite3.Connection) -> None:
    """Model calls per account per day, for the daily cap (server/usage.py)."""
    conn.execute(
        """
        create table if not exists model_usage (
            user_id text not null, day text not null, calls integer not null,
            primary key (user_id, day)
        )
        """
    )


def _m6_attachments(conn: sqlite3.Connection) -> None:
    """Files attached in chat; the bytes live under local/attachments (flag attachments)."""
    conn.executescript(
        """
        create table if not exists attachments (
            id text primary key, user_id text not null, conversation_id text,
            kind text not null check (kind in ('image', 'document')),
            name text not null, mime text not null, size integer not null, path text not null,
            chars integer not null default 0, parts integer not null default 0,
            page_images integer not null default 0, statement integer not null default 0,
            created_at text not null
        );
        create index if not exists attachments_user_conv on attachments(user_id, conversation_id);
        """
    )


def _m7_turns(conn: sqlite3.Connection) -> None:
    """The turn claim: a browser-made id per user message (a repeat is refused), the message a
    file came with, and one row per running turn (cleared when the server starts)."""
    if "client_id" not in _columns(conn, "messages"):
        conn.execute("alter table messages add column client_id text")
    if "message_id" not in _columns(conn, "attachments"):
        conn.execute("alter table attachments add column message_id integer")
    conn.executescript(
        """
        create unique index if not exists messages_client
            on messages(user_id, client_id) where client_id is not null;
        create table if not exists turns (
            conversation_id text primary key, user_id text not null, started_at text not null
        );
        """
    )


def _m8_chat_model(conn: sqlite3.Connection) -> None:
    """The model and thinking level picked for a chat; null means the configured default."""
    for column in ("model", "effort"):
        if column not in _columns(conn, "conversations"):
            conn.execute(f"alter table conversations add column {column} text")


def _m9_superseded(conn: sqlite3.Connection) -> None:
    """When an edit replaced this message (it and every later one in its chat); null = live.
    Kept, not deleted: feedback and traces on old replies stay."""
    if "superseded_at" not in _columns(conn, "messages"):
        conn.execute("alter table messages add column superseded_at text")


def _m10_extraction_log(conn: sqlite3.Connection) -> None:
    """One row per chat the nightly extraction sent to the model: the text that went in, the raw
    reply that came out, and what came of it, so zero facts can be checked without tracing."""
    conn.executescript(
        """
        create table if not exists extraction_log (
            id integer primary key, user_id text not null, day text not null,
            conversation_id text not null, at text not null, status text not null,
            input text not null, output text not null,
            found integer not null default 0, queued integer not null default 0,
            known integer not null default 0, dropped integer not null default 0
        );
        create index if not exists extraction_log_day on extraction_log(user_id, day);
        """
    )


STEPS: list[Callable[[sqlite3.Connection], None]] = [
    _m1_users, _m2_loops, _m3_fts_user, _m4_feedback, _m5_model_usage, _m6_attachments,
    _m7_turns, _m8_chat_model, _m9_superseded, _m10_extraction_log,
]  # fmt: skip


def migrate(conn: sqlite3.Connection) -> int:
    version = conn.execute("pragma user_version").fetchone()[0]
    for n, step in enumerate(STEPS, start=1):
        if version < n:
            with conn:
                step(conn)
                conn.execute(f"pragma user_version = {n}")
            version = n
    return version
