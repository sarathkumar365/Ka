"""Provider-neutral types. The loop only ever sees these; stdlib only."""

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

SOMETHING_WENT_WRONG = "Something went wrong. Try again."


class AdapterError(Exception):
    """`detail` is for the log and may name a type or a field. `user` is the only text a person
    sees, and only where we wrote it for them; with none, they see the generic line."""

    def __init__(self, detail: str, user: str | None = None) -> None:
        super().__init__(detail)
        self.user = user

    @property
    def user_text(self) -> str:
        return self.user or SOMETHING_WENT_WRONG


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON text; the loop parses it so bad JSON becomes a tool error


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: Decimal | None = None  # OpenRouter reports it; others leave it empty
    reasoning_tokens: int = 0  # thinking tokens, already inside completion_tokens


@dataclass
class Reply:
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""  # the model that answered; with fallbacks it can differ from the one asked
    reasoning_details: list | None = None  # opaque thinking blocks, sent back unchanged


class Adapter(Protocol):
    # tool_choice "none": the specs are sent but the model may not call them.
    # on_text set: the reply streams, each piece of answer text goes to it as it arrives, and the
    # whole Reply is still returned.
    def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: str | None = None,
        on_text: Callable[[str], None] | None = None,
    ) -> Reply: ...


def call_inner(
    inner: Adapter,
    messages: list[dict],
    tools: list[dict],
    tool_choice: str | None = None,
    on_text: Callable[[str], None] | None = None,
) -> Reply:
    """How a wrapper calls the adapter it wraps: on_text only when set, so an inner adapter
    written before streaming (a test double, an eval stub) keeps working."""
    if on_text is None:
        return inner.complete(messages, tools, tool_choice)
    return inner.complete(messages, tools, tool_choice, on_text=on_text)


@dataclass
class PendingWrite:
    summary: str
    diff: str
    apply: Callable[[], str]  # performs the write, returns a one-line result
    outbound: bool = False  # sends something out (a link to open), not a write: no loop may approve


class ToolInfo(Protocol):
    """What the loop needs to know about a tool to decide whether to run it."""

    name: str
    risk: str  # "safe" | "risky"
    untrusted: bool
    approval: bool
    memory: bool  # refused while outside text from earlier turns is in view
