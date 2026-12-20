"""Local first: when the first model cannot answer, the second gets the same call."""

import logging
from collections.abc import Callable

from server.agent.core import Adapter, AdapterError, Reply

log = logging.getLogger(__name__)


class FallbackAdapter:
    def __init__(
        self, primary: Adapter, backup: Adapter, on_fallback: Callable[[str], None]
    ) -> None:
        self.primary, self.backup, self.on_fallback = primary, backup, on_fallback

    @property
    def model(self) -> str:  # the model asked first; who answered is `Reply.model`
        return getattr(self.primary, "model", "unknown")

    def complete(
        self, messages: list[dict], tools: list[dict], tool_choice: str | None = None
    ) -> Reply:
        try:
            reply = self.primary.complete(messages, tools, tool_choice)
            if reply.tool_calls or (reply.text or "").strip():
                return reply
            reason = "local model gave no answer"
        except AdapterError as e:  # AdapterError text is safe to keep: no keys, no raw replies
            reason = str(e)
        except Exception as e:  # noqa: BLE001  a local server can answer in any shape
            log.warning("local model reply unreadable: %s", type(e).__name__)
            reason = "local model reply unreadable"
        self.on_fallback(reason)
        return self.backup.complete(messages, tools, tool_choice)
