"""SQLite for conversations, messages (with full-text index) and the pending queue.

Every row carries user_id; a Db instance only sees and writes its own user's rows."""

import json
import re
import secrets
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

from server.config import ModelChoice

from .migrations import migrate


@dataclass
class SearchHit:
    conversation_id: str
    message_id: int
    role: str
    snippet: str
    at: str


@dataclass
class PendingItem:
    id: int
    kind: str
    payload: dict
    source: str | None
    status: str
    created_at: str


@dataclass
class ConversationRow:
    id: str
    title: str
    started_at: str
    last_at: str


@dataclass
class ExtractionLogRow:
    """status: ok (reply read), unreadable (no JSON array in it), failed (model call failed)."""

    conversation_id: str
    at: str
    status: str
    input: str
    output: str
    found: int
    queued: int
    known: int
    dropped: int


@dataclass
class ActivityRow:
    id: int
    at: str
    kind: str
    text: str
    conversation_id: str | None


@dataclass
class IntakeJob:
    id: str
    kind: str
    status: str
    step: str
    message: str
    result: dict
    created_at: str


@dataclass
class Attachment:
    id: str
    conversation_id: str | None  # None until the chat message that carries it is sent
    kind: Literal["image", "document"]
    name: str
    mime: str
    size: int
    path: str  # relative to Config.attachments_dir
    chars: int  # extracted text length; 0 for images and scanned PDFs
    parts: int  # text parts of PART_CHARS for files_read
    page_images: int  # pages of a scanned PDF rendered to <id>-p<N>.jpg
    statement: bool  # the finance parser recognised it; binding marks the chat private
    created_at: str


ATTACHMENT_COLUMNS = (
    "id, conversation_id, kind, name, mime, size, path, chars, parts, page_images, statement,"
    " created_at"
)


def _attachment(row) -> Attachment:
    return Attachment(*row[:10], bool(row[10]), row[11])


class TurnBusy(Exception):
    """This conversation already has a turn running."""


class TooManyTurns(Exception):
    """The account already runs as many turns as it may."""


class DuplicateMessage(Exception):
    """A message with this browser-made id was already sent."""


class NotEditable(KeyError):
    """edit_of is not a live user message of this account in this chat."""


class Db:
    def __init__(
        self,
        path: Path | str,
        user_id: str,
        shared_threads: bool = False,
        init_schema: bool = True,
        _system: bool = False,
    ) -> None:
        if not user_id and not _system:
            raise ValueError("Db needs a user; use Db.system for auth")
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # one request = one connection used by one thread at a time, but FastAPI may hop threads
        self.conn = sqlite3.connect(str(path), check_same_thread=not shared_threads)
        self.user_id = user_id
        if init_schema:
            migrate(self.conn)

    @classmethod
    def system(cls, path: Path | str, shared_threads: bool = False) -> "Db":
        """No user: for auth and migrations only; user rows are not visible through it."""
        return cls(path, user_id="", shared_threads=shared_threads, _system=True)

    def new_conversation(self, now: datetime) -> str:
        cid = f"C-{now:%Y%m%d}-{secrets.token_hex(8)}"
        with self.conn:
            self.conn.execute(
                "insert into conversations (id, started_at, user_id) values (?, ?, ?)",
                (cid, now.isoformat(), self.user_id),
            )
        return cid

    def is_private(self, conv_id: str) -> bool:
        row = self.conn.execute(
            "select 1 from private_conversations where id=? and user_id=?", (conv_id, self.user_id)
        ).fetchone()
        return row is not None

    def mark_private(self, conv_id: str) -> None:
        with self.conn:
            self.conn.execute(
                "insert or ignore into private_conversations (id, user_id) values (?, ?)",
                (conv_id, self.user_id),
            )

    def loaded_toolkits(self, conv_id: str) -> list[str]:
        rows = self.conn.execute(
            "select toolkit from conversation_toolkits where conversation_id=? and user_id=?"
            " order by loaded_at",
            (conv_id, self.user_id),
        ).fetchall()
        return [r[0] for r in rows]

    def add_toolkit(self, conv_id: str, name: str, now: datetime) -> None:
        with self.conn:
            self.conn.execute(
                "insert or ignore into conversation_toolkits"
                " (conversation_id, toolkit, loaded_at, user_id) values (?,?,?,?)",
                (conv_id, name, now.isoformat(), self.user_id),
            )

    def conversation_exists(self, conv_id: str) -> bool:
        row = self.conn.execute(
            "select 1 from conversations where id=? and user_id=?", (conv_id, self.user_id)
        ).fetchone()
        return row is not None

    def chat_choice(self, conv_id: str) -> ModelChoice:
        row = self.conn.execute(
            "select model, effort from conversations where id=? and user_id=?",
            (conv_id, self.user_id),
        ).fetchone()
        return ModelChoice(*row) if row else ModelChoice(None, None)

    def add_message(
        self, conv_id: str, message: dict, now: datetime, trace_id: str | None = None
    ) -> int:
        if not self.conversation_exists(conv_id):
            raise KeyError("no such conversation")
        with self.conn:
            return self._insert_message(conv_id, message, now, trace_id)

    def _insert_message(
        self,
        conv_id: str,
        message: dict,
        now: datetime,
        trace_id: str | None = None,
        client_id: str | None = None,
    ) -> int:
        """The message row and its search row; the caller owns the transaction."""
        cur = self.conn.execute(
            "insert into messages (conversation_id, role, body, at, user_id, trace_id, client_id)"
            " values (?,?,?,?,?,?,?)",
            (
                conv_id, message["role"], json.dumps(message), now.isoformat(),
                self.user_id, trace_id, client_id,
            ),
        )  # fmt: skip
        text = message.get("content")
        if message["role"] in ("user", "assistant") and isinstance(text, str) and text:
            self.conn.execute(
                "insert into message_fts values (?,?,?,?,?,?)",
                (text, conv_id, cur.lastrowid, message["role"], now.isoformat(), self.user_id),
            )
        return cur.lastrowid

    def start_turn(
        self,
        conv_id: str | None,
        message: dict,
        client_id: str | None,
        attachment_ids: list[str],
        now: datetime,
        max_turns: int,
        choice: Callable[[ModelChoice], ModelChoice | None] | None = None,
        edit_of: int | None = None,
    ) -> tuple[str, int]:
        """Claim a turn in one transaction: the chat (made when conv_id is None), its model
        choice (`choice` gets the stored one and returns what to store, or None to leave it; it
        runs inside the claim, so two tabs cannot merge from a stale read), the user message, its files and the
        running-turn row. `edit_of` names a live user message of this chat: it and everything
        after it are marked superseded before the new message lands (NotEditable otherwise).
        Any refusal leaves nothing behind.
        Raises TurnBusy, TooManyTurns, DuplicateMessage or KeyError (NotEditable is one)."""
        if self.conn.in_transaction:
            self.conn.commit()
        self.conn.execute("begin immediate")  # one writer at a time: two tabs cannot both pass
        try:
            if conv_id is not None:
                if not self.conversation_exists(conv_id):
                    raise KeyError("no such conversation")
                if self.conn.execute(
                    "select 1 from turns where conversation_id=?", (conv_id,)
                ).fetchone():
                    raise TurnBusy(conv_id)
            running = self.conn.execute(
                "select count(*) from turns where user_id=?", (self.user_id,)
            ).fetchone()[0]
            if running >= max_turns:
                raise TooManyTurns()
            if client_id is not None and self.conn.execute(
                "select 1 from messages where user_id=? and client_id=?", (self.user_id, client_id)
            ).fetchone():
                raise DuplicateMessage(client_id)
            if edit_of is not None:
                if conv_id is None or not self.conn.execute(
                    "select 1 from messages where id=? and conversation_id=? and user_id=?"
                    " and role='user' and superseded_at is null",
                    (edit_of, conv_id, self.user_id),
                ).fetchone():
                    raise NotEditable(edit_of)
                self.conn.execute(
                    "update messages set superseded_at=? where conversation_id=? and user_id=?"
                    " and id>=? and superseded_at is null",
                    (now.isoformat(), conv_id, self.user_id, edit_of),
                )
            if conv_id is None:
                conv_id = f"C-{now:%Y%m%d}-{secrets.token_hex(8)}"
                self.conn.execute(
                    "insert into conversations (id, started_at, user_id) values (?, ?, ?)",
                    (conv_id, now.isoformat(), self.user_id),
                )
            if choice is not None and (picked := choice(self.chat_choice(conv_id))) is not None:
                self.conn.execute(
                    "update conversations set model=?, effort=? where id=? and user_id=?",
                    (picked.model, picked.effort, conv_id, self.user_id),
                )
            message_id = self._insert_message(conv_id, message, now, client_id=client_id)
            if self._link_attachments(attachment_ids, conv_id, message_id):
                self.conn.execute(
                    "insert or ignore into private_conversations (id, user_id) values (?, ?)",
                    (conv_id, self.user_id),
                )  # amounts are in the history now, as after a finance tool
            self.conn.execute(
                "insert into turns (conversation_id, user_id, started_at) values (?,?,?)",
                (conv_id, self.user_id, now.isoformat()),
            )
        except BaseException:
            self.conn.rollback()
            raise
        self.conn.commit()
        return conv_id, message_id

    def end_turn(self, conv_id: str) -> None:
        with self.conn:
            self.conn.execute(
                "delete from turns where conversation_id=? and user_id=?", (conv_id, self.user_id)
            )

    def clear_turns(self) -> int:
        """At server start: no turn survives a restart, every account's rows go."""
        with self.conn:
            return self.conn.execute("delete from turns").rowcount

    def messages(self, conv_id: str) -> list[dict]:
        rows = self.conn.execute(
            "select body from messages where conversation_id=? and user_id=?"
            " and superseded_at is null order by id",
            (conv_id, self.user_id),
        ).fetchall()
        return _repair([json.loads(r[0]) for r in rows])

    def user_ids(self, conv_id: str) -> list[int]:
        """Ids of the chat's live user messages, in order (the UI names one to edit)."""
        rows = self.conn.execute(
            "select id from messages where conversation_id=? and user_id=? and role='user'"
            " and superseded_at is null order by id",
            (conv_id, self.user_id),
        ).fetchall()
        return [r[0] for r in rows]

    def add_attachment(self, a: Attachment) -> None:
        with self.conn:
            self.conn.execute(
                f"insert into attachments ({ATTACHMENT_COLUMNS}, user_id)"
                " values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    a.id, a.conversation_id, a.kind, a.name, a.mime, a.size, a.path, a.chars,
                    a.parts, a.page_images, int(a.statement), a.created_at, self.user_id,
                ),
            )  # fmt: skip

    def get_attachment(self, att_id: str) -> Attachment | None:
        row = self.conn.execute(
            f"select {ATTACHMENT_COLUMNS} from attachments where id=? and user_id=?",
            (att_id, self.user_id),
        ).fetchone()
        return _attachment(row) if row else None

    def bind_attachments(self, ids: list[str], conv_id: str) -> list[Attachment]:
        """Tie uploads to the conversation whose message carries them. A missing id, another
        user's, or one already in a different conversation raises KeyError; nothing is bound."""
        with self.conn:
            if self._link_attachments(ids, conv_id, None):
                self.conn.execute(
                    "insert or ignore into private_conversations (id, user_id) values (?, ?)",
                    (conv_id, self.user_id),
                )
        return [a for i in ids if (a := self.get_attachment(i)) is not None]

    def _link_attachments(self, ids: list[str], conv_id: str, message_id: int | None) -> bool:
        """Inside the caller's transaction. The where clause wins a race with another chat
        claiming the same upload; KeyError rolls back the ones already linked. Returns whether
        any file is a recognised statement."""
        statement = False
        for i in ids:
            row = self.conn.execute(
                "select statement from attachments where id=? and user_id=?"
                " and (conversation_id is null or conversation_id=?)",
                (i, self.user_id, conv_id),
            ).fetchone()
            moved = self.conn.execute(
                "update attachments set conversation_id=?, message_id=coalesce(?, message_id)"
                " where id=? and user_id=? and (conversation_id is null or conversation_id=?)",
                (conv_id, message_id, i, self.user_id, conv_id),
            ).rowcount
            if row is None or not moved:
                raise KeyError("no such attachment")
            statement = statement or bool(row[0])
        return statement

    def hides_content(self, conv_id: str) -> bool:
        """Nothing from this chat leaves in traces, rating notes or search queries: a finance
        chat, or one holding files the owner attached (payslips, IDs, unknown statements)."""
        if self.is_private(conv_id):
            return True
        row = self.conn.execute(
            "select 1 from attachments where conversation_id=? and user_id=? limit 1",
            (conv_id, self.user_id),
        ).fetchone()
        return row is not None

    def attachments_in(self, conv_id: str) -> list[Attachment]:
        rows = self.conn.execute(
            f"select {ATTACHMENT_COLUMNS} from attachments where conversation_id=? and user_id=?"
            " order by created_at, id",
            (conv_id, self.user_id),
        ).fetchall()
        return [_attachment(r) for r in rows]

    def delete_stale_unbound(self, before: datetime) -> list[str]:
        """Uploads never sent in a message; returns their paths so the caller removes the files."""
        rows = self.conn.execute(
            "select path from attachments"
            " where user_id=? and conversation_id is null and created_at < ?",
            (self.user_id, before.isoformat()),
        ).fetchall()
        with self.conn:
            self.conn.execute(
                "delete from attachments"
                " where user_id=? and conversation_id is null and created_at < ?",
                (self.user_id, before.isoformat()),
            )
        return [r[0] for r in rows]

    def assistant_ids(self, conv_id: str) -> list[int]:
        rows = self.conn.execute(
            "select id from messages where conversation_id=? and user_id=? and role='assistant'"
            " and superseded_at is null order by id",
            (conv_id, self.user_id),
        ).fetchall()
        return [r[0] for r in rows]

    def set_feedback(
        self, message_id: int, rating: Literal["up", "down"], note: str | None, now: datetime
    ) -> str | None:
        """Upsert this user's rating of one of Ka's replies; returns the reply's trace id."""
        row = self.conn.execute(
            "select conversation_id, trace_id from messages"
            " where id=? and user_id=? and role='assistant'",
            (message_id, self.user_id),
        ).fetchone()
        if row is None:
            raise KeyError("no such message")
        stamp = now.isoformat()
        with self.conn:
            self.conn.execute(
                "insert into feedback (user_id, message_id, conversation_id, rating, note,"
                " created, updated) values (?,?,?,?,?,?,?)"
                " on conflict (user_id, message_id) do update set"
                " rating=excluded.rating, note=excluded.note, updated=excluded.updated",
                (self.user_id, message_id, row[0], rating, note, stamp, stamp),
            )
        return row[1]

    def current_feedback(self, message_id: int) -> tuple[str, str | None, str | None, bool] | None:
        """(rating, note, trace id, chat is private) as saved now, or None."""
        row = self.conn.execute(
            "select f.rating, f.note, m.trace_id, f.conversation_id from feedback f"
            " join messages m on m.id = f.message_id"
            " where f.message_id=? and f.user_id=?",
            (message_id, self.user_id),
        ).fetchone()
        if row is None:
            return None
        return row[0], row[1], row[2], self.hides_content(row[3])

    def feedback_for(self, conv_id: str) -> dict[int, dict]:
        rows = self.conn.execute(
            "select message_id, rating, note from feedback where conversation_id=? and user_id=?",
            (conv_id, self.user_id),
        ).fetchall()
        return {r[0]: {"rating": r[1], "note": r[2]} for r in rows}

    def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        words = re.findall(r"\w+", query)
        if not words:
            return []
        match = " ".join(f'"{w}"' for w in words)
        rows = self.conn.execute(
            "select f.conversation_id, f.message_id, f.role,"
            " snippet(message_fts, 0, '[', ']', '…', 12), f.at"
            " from message_fts f join conversations c on c.id = f.conversation_id"
            " join messages m on m.id = f.message_id"
            " where message_fts match ? and f.user_id=? and c.user_id=?"
            " and m.superseded_at is null order by rank limit ?",
            (match, self.user_id, self.user_id, limit),
        ).fetchall()
        return [SearchHit(*r) for r in rows]

    def conversations_on(self, day: date) -> list[str]:
        rows = self.conn.execute(
            "select distinct conversation_id from messages where at like ? and user_id=?"
            " and superseded_at is null order by 1",
            (f"{day.isoformat()}%", self.user_id),
        ).fetchall()
        return [r[0] for r in rows]

    def add_pending(
        self, kind: str, payload: dict, source: str | None, now: datetime, key: str | None = None
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                "insert into pending (kind, payload, source, norm_key, created_at, user_id)"
                " values (?,?,?,?,?,?)",
                (kind, json.dumps(payload), source, key, now.isoformat(), self.user_id),
            )
        return cur.lastrowid

    def list_pending(self, status: str = "pending") -> list[PendingItem]:
        rows = self.conn.execute(
            "select id, kind, payload, source, status, created_at from pending"
            " where status=? and user_id=? order by id",
            (status, self.user_id),
        ).fetchall()
        return [PendingItem(r[0], r[1], json.loads(r[2]), r[3], r[4], r[5]) for r in rows]

    def get_pending(self, item_id: int) -> PendingItem | None:
        rows = self.conn.execute(
            "select id, kind, payload, source, status, created_at from pending"
            " where id=? and user_id=?",
            (item_id, self.user_id),
        ).fetchall()
        r = rows[0] if rows else None
        return PendingItem(r[0], r[1], json.loads(r[2]), r[3], r[4], r[5]) if r else None

    def set_pending_payload(self, item_id: int, payload: dict) -> None:
        with self.conn:
            self.conn.execute(
                "update pending set payload=? where id=? and user_id=?",
                (json.dumps(payload), item_id, self.user_id),
            )

    def set_pending_status(self, item_id: int, status: Literal["approved", "rejected"]) -> None:
        with self.conn:
            self.conn.execute(
                "update pending set status=? where id=? and user_id=?",
                (status, item_id, self.user_id),
            )

    def list_conversations(self, limit: int = 100) -> list[ConversationRow]:
        rows = self.conn.execute(
            "select c.id, c.started_at,"
            " coalesce((select max(at) from messages m"
            "  where m.conversation_id=c.id and m.user_id=c.user_id"
            "  and m.superseded_at is null), c.started_at),"
            " (select json_extract(body, '$.content') from messages m"
            "  where m.conversation_id=c.id and m.user_id=c.user_id and m.role='user'"
            "  and m.superseded_at is null order by m.id limit 1)"
            " from conversations c where c.user_id=? order by 3 desc, c.id desc limit ?",
            (self.user_id, limit),
        ).fetchall()
        return [
            ConversationRow(r[0], " ".join(str(r[3] or "").split())[:60] or "New chat", r[1], r[2])
            for r in rows
        ]

    def add_activity(
        self, kind: str, text: str, now: datetime, conversation_id: str | None = None
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                "insert into activity (at, kind, text, conversation_id, user_id) values (?,?,?,?,?)",
                (now.isoformat(), kind, text, conversation_id, self.user_id),
            )
        return cur.lastrowid

    def add_extraction_log(self, day: date, now: datetime, row: ExtractionLogRow) -> None:
        with self.conn:
            self.conn.execute(
                "insert into extraction_log (user_id, day, conversation_id, at, status, input,"
                " output, found, queued, known, dropped) values (?,?,?,?,?,?,?,?,?,?,?)",
                (self.user_id, day.isoformat(), row.conversation_id, now.isoformat(), row.status,
                 row.input, row.output, row.found, row.queued, row.known, row.dropped),
            )  # fmt: skip

    def prune_extraction_log(self, before: date) -> None:
        """Drop the rows of days extracted before `before`, with those days' retry state (which
        chats are done, unreadable tries); the log is for checking recent runs."""
        with self.conn:
            self.conn.execute(
                "delete from extraction_log where user_id=? and day<?",
                (self.user_id, before.isoformat()),
            )
            for prefix in ("extraction_done:", "extraction_unreadable:"):
                self.conn.execute(
                    "delete from app_state where user_id=? and key like ? and key<?",
                    (self.user_id, prefix + "%", prefix + before.isoformat()),
                )

    def extraction_log(self, day: date) -> list[ExtractionLogRow]:
        rows = self.conn.execute(
            "select conversation_id, at, status, input, output, found, queued, known, dropped"
            " from extraction_log where user_id=? and day=? order by id",
            (self.user_id, day.isoformat()),
        ).fetchall()
        return [ExtractionLogRow(*r) for r in rows]

    def list_activity(self, limit: int = 200) -> list[ActivityRow]:
        rows = self.conn.execute(
            "select id, at, kind, text, conversation_id from activity where user_id=?"
            " order by id desc limit ?",
            (self.user_id, limit),
        ).fetchall()
        return [ActivityRow(*r) for r in rows]

    def get_state(self, key: str) -> str | None:
        r = self.conn.execute(
            "select value from app_state where key=? and user_id=?", (key, self.user_id)
        ).fetchone()
        return r[0] if r else None

    def set_state(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "insert into app_state (user_id, key, value) values (?, ?, ?)"
                " on conflict(user_id, key) do update set value=excluded.value",
                (self.user_id, key, value),
            )

    def new_intake_job(
        self, kind: Literal["documents", "memory", "onboarding"], now: datetime
    ) -> str:
        job_id = f"I-{now:%Y%m%d}-{secrets.token_hex(8)}"
        with self.conn:
            self.conn.execute(
                "insert into intake_jobs (id, kind, status, created_at, user_id) values (?,?,?,?,?)",
                (job_id, kind, "queued", now.isoformat(), self.user_id),
            )
        return job_id

    def update_intake_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        step: str | None = None,
        message: str | None = None,
        result: dict | None = None,
    ) -> None:
        sets = {"status": status, "step": step, "message": message}
        if result is not None:
            sets["result"] = json.dumps(result)
        sets = {k: v for k, v in sets.items() if v is not None}
        if not sets:
            return
        with self.conn:
            self.conn.execute(
                f"update intake_jobs set {', '.join(f'{k}=?' for k in sets)} where id=? and user_id=?",
                (*sets.values(), job_id, self.user_id),
            )

    def get_intake_job(self, job_id: str) -> IntakeJob | None:
        r = self.conn.execute(
            "select id, kind, status, step, message, result, created_at from intake_jobs"
            " where id=? and user_id=?",
            (job_id, self.user_id),
        ).fetchone()
        return IntakeJob(r[0], r[1], r[2], r[3], r[4], json.loads(r[5]), r[6]) if r else None

    def running_intake_job(self) -> str | None:
        r = self.conn.execute(
            "select id from intake_jobs where status in ('queued','running') and user_id=? limit 1",
            (self.user_id,),
        ).fetchone()
        return r[0] if r else None

    def fail_interrupted_intake_jobs(self) -> int:
        with self.conn:
            cur = self.conn.execute(
                "update intake_jobs set status='failed', message='interrupted'"
                " where status in ('queued','running')"
            )
        return cur.rowcount

    def pending_exists(self, kind: str, key: str) -> bool:
        row = self.conn.execute(
            "select 1 from pending where kind=? and norm_key=? and user_id=?"
            " and status in ('pending', 'rejected')",
            (kind, key, self.user_id),
        ).fetchone()
        return row is not None


def _repair(messages: list[dict]) -> list[dict]:
    """Give every tool call a result so an interrupted turn can still be sent to a model."""
    out: list[dict] = []
    i = 0
    while i < len(messages):
        m = messages[i]
        out.append(m)
        i += 1
        if m.get("role") == "assistant" and m.get("tool_calls"):
            answered: set[str] = set()
            while i < len(messages) and messages[i].get("role") == "tool":
                answered.add(messages[i]["tool_call_id"])
                out.append(messages[i])
                i += 1
            for call in m["tool_calls"]:
                if call["id"] not in answered:
                    out.append(_interrupted(call["id"]))
    return out


INTERRUPTED = "interrupted: no result recorded"


def _interrupted(call_id: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": call_id, "content": INTERRUPTED}
