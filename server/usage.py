"""A daily cap on model calls per account, so no account can run up the owner's bill.

Every model call made for an account (chat, the page summariser, loops, intake, suggestions)
goes through DailyLimitAdapter. The count lives in SQLite, so it holds across threads and
restarts; the day is the server's local day.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from server.agent.core import AdapterError, call_inner
from server.config import Config
from server.store.db import Db

_READY: set[Path] = set()  # databases whose schema this process already checked


def take_call(cfg: Config, today: date | None = None) -> bool:
    """Count one call; False, and nothing counted, once the account used up today's calls."""
    day = (today or date.today()).isoformat()
    # runs on every model call: check the schema once per database, not once per call
    db = Db(cfg.db_path, cfg.user_id, shared_threads=True, init_schema=cfg.db_path not in _READY)
    _READY.add(cfg.db_path)
    try:
        with db.conn:
            cur = db.conn.execute(
                "insert into model_usage (user_id, day, calls) values (?,?,1)"
                " on conflict (user_id, day) do update set calls = calls + 1"
                " where calls < ?",
                (cfg.user_id, day, cfg.daily_model_calls),
            )
        return cur.rowcount == 1
    finally:
        db.conn.close()


class DailyLimitAdapter:
    def __init__(self, inner, cfg: Config) -> None:
        self.inner, self.cfg = inner, cfg

    @property
    def model(self) -> str:  # the inner adapter's, read live: a fallback inside changes it
        return getattr(self.inner, "model", "unknown")

    def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: str | None = None,
        on_text: Callable[[str], None] | None = None,
    ):
        if not take_call(self.cfg):
            text = (
                f"daily limit of {self.cfg.daily_model_calls} model calls reached; "
                "it resets tomorrow"
            )
            raise AdapterError(text, user=text)
        return call_inner(self.inner, messages, tools, tool_choice, on_text)


def limited(cfg: Config, adapter):
    return DailyLimitAdapter(adapter, cfg)
