"""Local first: when the first model cannot answer, the second gets the same call."""

import logging
from collections.abc import Callable

from .base import Adapter, AdapterError, Reply

log = logging.getLogger(__name__)


class FallbackAdapter:
    def __init__(
        self, primary: Adapter, backup: Adapter, on_fallback: Callable[[str], None]
    ) -> None:
        self.primary, self.backup, self.on_fallback = primary, backup, on_fallback
        self.model = _name(primary)  # who answered the last call: traces and the cost cap read it

    def complete(self, messages: list[dict], tools: list[dict]) -> Reply:
        self.model = _name(self.primary)
        try:
            return self.primary.complete(messages, tools)
        except AdapterError as e:  # AdapterError text is safe to keep: no keys, no raw replies
            reason = str(e)
        except Exception as e:  # noqa: BLE001  a local server can answer in any shape
            log.warning("local model reply unreadable: %s", type(e).__name__)
            reason = "local model reply unreadable"
        self.on_fallback(reason)
        self.model = _name(self.backup)
        return self.backup.complete(messages, tools)


def _name(adapter: Adapter) -> str:
    return getattr(adapter, "model", "unknown")
