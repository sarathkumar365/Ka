from collections.abc import Callable
from dataclasses import dataclass

from server.agent.core import AdapterError, Reply


@dataclass
class Partial:
    """A scripted streamed reply that breaks: `text` goes out, then `error` is raised."""

    text: str
    error: AdapterError


class FakeAdapter:
    """Scripted replies for tests and evals; records the messages of every call.
    chunk: with on_text set, a reply's text is streamed in slices of this many characters."""

    def __init__(self, replies: list[Reply | Partial], chunk: int | None = None) -> None:
        self.replies = list(replies)
        self.chunk = chunk
        self.calls: list[list[dict]] = []
        self.tools: list[list[dict]] = []
        self.tool_choices: list[str | None] = []

    def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: str | None = None,
        on_text: Callable[[str], None] | None = None,
    ) -> Reply:
        self.calls.append([dict(m) for m in messages])
        self.tools.append(tools)
        self.tool_choices.append(tool_choice)
        assert self.replies, "FakeAdapter script exhausted"
        item = self.replies.pop(0)
        if isinstance(item, Partial):
            if on_text is not None and item.text:
                on_text(item.text)
            raise item.error
        if on_text is not None and item.text:
            size = self.chunk or len(item.text)
            for i in range(0, len(item.text), size):
                on_text(item.text[i : i + size])
        return item
