"""Local first: when the first model cannot answer, the second gets the same call."""

from collections.abc import Callable

from .base import Adapter, AdapterError, Reply


class FallbackAdapter:
    def __init__(
        self, primary: Adapter, backup: Adapter, on_fallback: Callable[[str], None]
    ) -> None:
        self.primary, self.backup, self.on_fallback = primary, backup, on_fallback
        self.model = getattr(primary, "model", "unknown")  # tracing labels spans with it

    def complete(self, messages: list[dict], tools: list[dict]) -> Reply:
        try:
            return self.primary.complete(messages, tools)
        except AdapterError as e:  # AdapterError text is safe to keep: no keys, no raw replies
            self.on_fallback(str(e))
            return self.backup.complete(messages, tools)
