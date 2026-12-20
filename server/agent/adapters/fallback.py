"""Local first: when the first model cannot answer, the second gets the same call."""

import logging
from collections.abc import Callable

from server.agent.core import Adapter, AdapterError, Reply, call_inner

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
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: str | None = None,
        on_text: Callable[[str], None] | None = None,
    ) -> Reply:
        """Once the first model has shown text, the backup never takes over: its answer would
        follow half of another one. The failure goes up instead."""
        sent = False
        shown = None
        if on_text is not None:

            def shown(piece: str) -> None:
                nonlocal sent
                sent = True
                on_text(piece)

        try:
            reply = call_inner(self.primary, messages, tools, tool_choice, shown)
            if reply.tool_calls or (reply.text or "").strip():
                return reply
            if sent:
                raise AdapterError("local model stopped after text was shown")
            reason = "local model gave no answer"
        except AdapterError as e:  # AdapterError text is safe to keep: no keys, no raw replies
            if sent:
                raise
            reason = str(e)
        except Exception as e:  # noqa: BLE001  a local server can answer in any shape
            log.warning("local model reply unreadable: %s", type(e).__name__)
            if sent:
                raise AdapterError("local model reply unreadable after text was shown") from None
            reason = "local model reply unreadable"
        self.on_fallback(reason)
        return call_inner(self.backup, messages, tools, tool_choice, on_text)
