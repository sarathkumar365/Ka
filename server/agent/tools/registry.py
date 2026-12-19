"""Tool registry: name, description, validated args, READ or WRITE, and the approval seam."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, is_dataclass
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from server.agent.core import PendingWrite
from server.config import Config
from server.finance.store import FinanceStore
from server.integrations.data_repo.loader import KaData, load_data
from server.integrations.data_repo.schemas.common import KaModel
from server.integrations.openrouter_catalog import Catalog
from server.store.db import Db


class ToolError(Exception):
    """The message goes back to the model as the tool result."""


@dataclass
class ToolContext:
    config: Config
    store: FinanceStore
    today: Callable[[], date] | None = None  # default: today in the account's time zone
    db: Db | None = None
    conversation_id: str | None = None
    # A loop run wraps every adapter a tool builds (the page summariser), so its limits see them.
    wrap_adapter: Callable[[Any], Any] | None = None
    # What each model can do (the web app's catalogue); images go only to models it says see them.
    catalog: Catalog | None = None

    def __post_init__(self) -> None:
        if self.today is None:
            from server.users import local_today

            config = self.config
            self.today = lambda: local_today(config)

    def mark_private(self) -> None:
        """The result holds finance data: traces drop this chat's content, extraction its numbers."""
        if self.db is not None and self.conversation_id is not None:
            self.db.mark_private(self.conversation_id)

    @property
    def data(self) -> KaData:
        # Reloaded each time so a committed change is visible at once; the files are small.
        return load_data(self.config.data_repo)


@dataclass(frozen=True)
class Tool:
    """Labels live in code: a tricked model cannot change a tool's toolkit or risk."""

    name: str  # "<toolkit>_<verb>" outside core
    description: str
    args_model: type[KaModel]
    fn: Callable[[Any, ToolContext], Any]
    toolkit: str = "core"
    risk: Literal["safe", "risky"] = "safe"  # risky: writes, deletes, moves money, sends data out
    approval: bool = False  # True: fn returns a PendingWrite for the loop to show and apply
    untrusted: bool = False  # result carries outside text (web, statements, email)
    private: bool = False  # result holds finance data: the conversation is marked private
    flag: str | None = None  # feature flag that must be on for the model to see it
    activity: str = ""  # activity-log sentence; never echoes argument values
    memory: bool = False  # saves memory without a card: blocked while earlier outside text is in view


REGISTRY: dict[str, Tool] = {}


def tool(
    name: str,
    description: str,
    args_model: type[KaModel],
    *,
    risk: Literal["safe", "risky"],
    toolkit: str = "core",
    approval: bool = False,
    untrusted: bool = False,
    private: bool = False,
    flag: str | None = None,
    activity: str = "",
    memory: bool = False,
):
    if toolkit != "core" and not name.startswith(f"{toolkit}_"):
        raise ValueError(f"{name}: tools of toolkit {toolkit} need the prefix {toolkit}_")
    if approval and risk != "risky":
        raise ValueError(f"{name}: a tool that needs approval must be labelled risky")

    def register(fn: Callable[[Any, ToolContext], Any]):
        if name in REGISTRY:
            raise ValueError(f"tool already registered: {name}")
        REGISTRY[name] = Tool(
            name, description, args_model, fn, toolkit, risk, approval, untrusted, private, flag,
            activity, memory,
        )  # fmt: skip
        return fn

    return register


def to_json(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if is_dataclass(value) and not isinstance(value, type):
        return to_json(asdict(value))
    if isinstance(value, dict):
        return {k: to_json(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [to_json(v) for v in value]
    if isinstance(value, date):
        return value.isoformat()
    if hasattr(value, "as_tuple"):  # Decimal: keep money exact as a string
        return str(value)
    return value


def run_tool(name: str, raw_args: dict, ctx: ToolContext) -> Any:
    t = REGISTRY.get(name)
    if t is None:
        raise ToolError(f"unknown tool: {name}")
    try:
        args = t.args_model(**raw_args)
    except ValidationError as e:
        details = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
        raise ToolError(f"invalid arguments for {name}: {details}") from e
    result = t.fn(args, ctx)
    if t.approval:
        if not isinstance(result, PendingWrite):
            raise TypeError(f"{name} is approval-gated and must return PendingWrite")
        return result
    if isinstance(result, PendingWrite):  # a safe tool may still ask first in some cases
        return result
    return to_json(result)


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
