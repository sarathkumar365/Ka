"""Provider-neutral model interface. The loop only ever sees these types."""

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
    def complete(self, messages: list[dict], tools: list[dict]) -> Reply: ...


def tool_specs(tools) -> list[dict]:
    """JSON tool specs for the model, from Tool objects (or a name -> Tool dict)."""
    if isinstance(tools, dict):
        tools = tools.values()
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": f"{t.description} ({t.risk})",
                "parameters": t.args_model.model_json_schema(),
            },
        }
        for t in tools
    ]
