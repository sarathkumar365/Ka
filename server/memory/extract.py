"""Nightly extraction: read a day's chats, queue new facts. The owner approves them later."""

import json
import logging
import re
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from server.agent.core import Adapter, AdapterError
from server.integrations.data_repo.loader import KaData
from server.store.db import Db, ExtractionLogRow
from server.tracing import private_content

from .pending import PendingError, queue_memory

log = logging.getLogger(__name__)

TOPIC = re.compile(r"^[a-z][a-z_]{1,30}$")  # same pattern as MemoryEntry.topic
TYPES = {"fact", "preference", "rule"}
# Tries per chat whose reply holds no JSON array (the first try and two retries). Past that the
# chat counts as done: one chat the model cannot answer must not block every later day.
MAX_UNREADABLE = 3
LOG_DAYS = 30  # extraction_log keeps the days extracted in this window before the run

INSTRUCTION = """You read what the owner said to their assistant and list NEW lasting things worth
remembering about the owner: facts, preferences, rules. Only the owner's own words are evidence.
Ignore one-off requests, questions and anything about money amounts. Reply with only a JSON array
of objects {"topic": "snake_case_name", "type": "fact"|"preference"|"rule", "text": "...",
"replaces": "M-xxxx" or null}. Each topic holds one memory: if the topic is already listed below,
"text" is the WHOLE topic rewritten from that entry plus what is new, not just the new part. Entries
marked "(no topic)" have none: when a new item contradicts or updates one, give it a topic and set
"replaces" to that entry's id; otherwise leave "replaces" null. Empty array if nothing.

Existing memories:
"""


def _transcript(messages: list[dict]) -> str:
    return "\n".join(f"user: {m['content']}" for m in messages if m["role"] == "user" and m.get("content"))


def read_items(text: str) -> list[dict] | None:
    """The items in a reply; None when it holds no JSON array, so "no facts" (an empty array)
    stays different from a reply that could not be read."""
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < start:
        return None
    try:
        items = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(items, list):
        return None
    return [i for i in items if isinstance(i, dict) and isinstance(i.get("text"), str)]


def parse_items(text: str) -> list[dict]:
    return read_items(text) or []


@dataclass
class Extracted:
    """What one day's run did: chats read, items the model returned, and where each went."""

    chats: int = 0
    found: int = 0
    queued: int = 0
    known: int = 0  # already in memory or already pending
    dropped: int = 0  # a number from a private chat, a bad topic, or refused by the queue
    unreadable: int = 0  # chats given up after MAX_UNREADABLE unreadable replies

    def summary(self) -> str:
        chats = f"{self.chats} chat{'' if self.chats == 1 else 's'} read"
        facts = f"{self.found} fact{'' if self.found == 1 else 's'} found"
        gave_up = (
            f"; {self.unreadable} chat{'' if self.unreadable == 1 else 's'} given up (reply unreadable)"
            if self.unreadable
            else ""
        )
        if not self.found:
            return f"{chats}, {facts}{gave_up}"
        parts = [f"{self.queued} queued"]
        parts += [f"{self.known} already known"] if self.known else []
        parts += [f"{self.dropped} dropped"] if self.dropped else []
        return f"{chats}, {facts}: {', '.join(parts)}{gave_up}"


def extract_memories(
    day: date,
    db: Db,
    data: KaData,
    adapter: Adapter,
    now: datetime,
) -> Extracted:
    existing = (
        "\n".join(
            f"{e.id} [{e.topic}]: {e.text}" if e.topic else f"{e.id} (no topic): {e.text}"
            for e in data.memory.entries
            if e.status == "active"
        )
        or "(none)"
    )
    result = Extracted()
    failed = unreadable = 0
    done_key = f"extraction_done:{day.isoformat()}"
    # A retried day skips chats that already succeeded: a second pass rewords facts into duplicates.
    done = set(json.loads(db.get_state(done_key) or "[]"))
    tries_key = f"extraction_unreadable:{day.isoformat()}"
    tries: dict[str, int] = json.loads(db.get_state(tries_key) or "{}")  # chat id -> unreadable replies
    for cid in db.conversations_on(day):
        if cid in done:
            continue
        private = db.is_private(cid)
        messages = db.messages(cid)
        if not any(m["role"] == "user" for m in messages):
            continue
        prompt = [
            {"role": "system", "content": INSTRUCTION + existing},
            {"role": "user", "content": _transcript(messages)},
        ]
        row = ExtractionLogRow(cid, now.isoformat(), "ok", prompt[1]["content"], "", 0, 0, 0, 0)
        try:
            with private_content() if private else nullcontext():
                reply = adapter.complete(prompt, [])
        except AdapterError as e:
            log.warning("extraction skipped for %s: %s", cid, e)
            failed += 1
            row.status, row.output = "failed", str(e)
            db.add_extraction_log(day, now, row)
            continue
        row.output = reply.text or ""
        items = read_items(row.output)
        if items is None:
            row.status = "unreadable"
            db.add_extraction_log(day, now, row)
            tries[cid] = tries.get(cid, 0) + 1
            db.set_state(tries_key, json.dumps(tries))
            if tries[cid] < MAX_UNREADABLE:
                log.warning("extraction reply for %s could not be read (try %d)", cid, tries[cid])
                unreadable += 1
                continue
            log.warning("extraction gave up on %s: %d unreadable replies", cid, tries[cid])
            result.unreadable += 1
            done.add(cid)
            db.set_state(done_key, json.dumps(sorted(done)))
            continue
        row.found = len(items)
        for item in items:
            row.dropped += 1  # undone below once the item reaches the queue
            if private and re.search(r"\d", item["text"]):
                # memories reach every system prompt, default model included: no amounts
                log.warning("dropped item with a number from private chat %s", cid)
                continue
            topic = item.get("topic")
            if topic is not None and not (isinstance(topic, str) and TOPIC.match(topic)):
                log.warning("dropped item with bad topic %r from %s", topic, cid)
                continue
            kind = item.get("type") if item.get("type") in TYPES else "fact"
            replaces = item.get("replaces")
            replaces = replaces if isinstance(replaces, str) else None  # a list would crash the day
            try:
                queued = queue_memory(db, data, item["text"], kind, replaces, cid, now, topic=topic)
            except PendingError as e:
                log.warning("dropped item from %s: %s", cid, e)
                continue
            row.dropped -= 1
            if queued["queued"]:
                row.queued += 1
            else:
                row.known += 1
        log.info(
            "extracted %s: %d found, %d queued, %d known, %d dropped",
            cid, row.found, row.queued, row.known, row.dropped,
        )  # fmt: skip
        db.add_extraction_log(day, now, row)
        result.chats += 1
        result.found += row.found
        result.queued += row.queued
        result.known += row.known
        result.dropped += row.dropped
        done.add(cid)
        db.set_state(done_key, json.dumps(sorted(done)))
    # a back-dated run (`ka extract --date`) keeps its own day: the window ends at the older date
    db.prune_extraction_log(min(now.date(), day) - timedelta(days=LOG_DAYS))
    if failed or unreadable:
        # Items already queued stay (the queue dedupes a retry); the day must be tried again.
        problems = [f"the model was unavailable for {failed} chat(s)"] if failed else []
        problems += [f"the reply could not be read for {unreadable} chat(s)"] if unreadable else []
        text = f"{'; '.join(problems)} on {day}; that day will be tried again"
        raise AdapterError(text, user=text)
    return result
