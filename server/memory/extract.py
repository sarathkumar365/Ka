"""Nightly extraction: read a day's chats, queue new facts. The owner approves them later."""

import json
import logging
import re
from contextlib import nullcontext
from datetime import date, datetime

from server.agent.adapters import Adapter, AdapterError
from server.integrations.data_repo.loader import KaData
from server.store.db import Db
from server.tracing import private_content

from .pending import PendingError, queue_memory

log = logging.getLogger(__name__)

TOPIC = re.compile(r"^[a-z][a-z_]{1,30}$")  # same pattern as MemoryEntry.topic
TYPES = {"fact", "preference", "rule"}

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


def parse_items(text: str) -> list[dict]:
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < start:
        return []
    try:
        items = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return []
    return [i for i in items if isinstance(i, dict) and isinstance(i.get("text"), str)]


def extract_memories(
    day: date,
    db: Db,
    data: KaData,
    adapter: Adapter,
    now: datetime,
) -> int:
    existing = (
        "\n".join(
            f"{e.id} [{e.topic}]: {e.text}" if e.topic else f"{e.id} (no topic): {e.text}"
            for e in data.memory.entries
            if e.status == "active"
        )
        or "(none)"
    )
    queued = 0
    failed = 0
    done_key = f"extraction_done:{day.isoformat()}"
    # A retried day skips chats that already succeeded: a second pass rewords facts into duplicates.
    done = set(json.loads(db.get_state(done_key) or "[]"))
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
        try:
            with private_content() if private else nullcontext():
                reply = adapter.complete(prompt, [])
        except AdapterError as e:
            log.warning("extraction skipped for %s: %s", cid, e)
            failed += 1
            continue
        for item in parse_items(reply.text or ""):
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
                result = queue_memory(db, data, item["text"], kind, replaces, cid, now, topic=topic)
            except PendingError as e:
                log.warning("dropped item from %s: %s", cid, e)
                continue
            queued += result["queued"]
        done.add(cid)
        db.set_state(done_key, json.dumps(sorted(done)))
    if failed:
        # Items already queued stay (the queue dedupes a retry); the day must be tried again.
        raise AdapterError(f"model unavailable for {failed} conversation(s) on {day}")
    return queued
