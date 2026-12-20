"""The Ka harness around the core loop: one chat turn with Ka's database, prompt, toolkits,
attachments and tracing plugged in through `KaSession`. The loop rules live in `server/agent/core`."""

import dataclasses
import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from server.agent.core import Adapter, Event, PendingWrite, Span, Step, run_loop
from server.attachments.expand import expand, has_attachments
from server.store.db import Db
from server.toolkits.base import available, visible_tools
from server.tracing import tool_span, turn_span

from .context import (
    REMOVED,
    compact_history,
    conversation_read_untrusted,
    thinking_for,
    wrap_untrusted,
)
from .prompt import build_system_prompt
from .tools import REGISTRY, ToolContext, ToolError, run_tool
from .tools.registry import tool_specs

REMEMBER_BLOCKED = (
    "blocked: outside text from earlier in this conversation is still in view; "
    "use propose_memory so the owner approves it"
)


@dataclass
class KaSession:
    """What the core loop sees of Ka for one turn."""

    db: Db
    ctx: ToolContext
    conv_id: str
    start: int  # index of this turn's user message
    stamp: str  # the owner's local time, prefixed to the model copy of the user message
    hidden: frozenset[str]  # tools a loop run hides
    trace_id: str | None
    asked: str  # the model asked first: images and thinking follow it
    system: dict  # built once per turn
    now: Callable[[], datetime] = datetime.now
    image_cache: dict[str, dict] = field(default_factory=dict)  # every model call resends them

    def step(self) -> Step:
        visible = [  # load_toolkit adds more mid-turn, so this is recomputed every step
            t
            for t in visible_tools(self.ctx.config, self.db.loaded_toolkits(self.conv_id))
            if t.name not in self.hidden
        ]
        history = compact_history(self.db.messages(self.conv_id), self.start)
        # expand runs whenever refs exist, flag on or off: an unknown message key fails the call
        model_copy = expand(
            _with_now(history, self.start, self.stamp),
            self.db, self.ctx.config, self.asked, self.ctx.catalog, self.image_cache,
        )  # fmt: skip
        # Statement text and movie data from earlier turns stay in the model input (only web
        # results are compacted), so a planted line could still steer remember a turn later.
        in_view = conversation_read_untrusted(
            [m for m in history if m.get("content") != REMOVED]
        ) or has_attachments(history[: self.start])  # files from earlier turns are still in view
        return Step(
            messages=[self.system, *thinking_for(model_copy, self.asked)],
            tools=visible,
            specs=tool_specs(visible),
            earlier_untrusted=in_view,
        )

    def save(self, message: dict) -> int:
        if message["role"] == "assistant":
            return self.db.add_message(self.conv_id, message, self.now(), self.trace_id)
        return self.db.add_message(self.conv_id, message, self.now())

    def run_tool(self, name: str, args: dict) -> str | PendingWrite:
        tool = REGISTRY.get(name)
        untrusted = tool is not None and tool.untrusted
        try:
            result = run_tool(name, args, self.ctx)
        except ToolError as e:
            return f"error: {e}"
        except Exception as e:  # noqa: BLE001  a broken tool must not kill the turn; the model sees the failure
            return f"error: {type(e).__name__}: {e}"
        if isinstance(result, PendingWrite):
            inner = result.apply

            def apply() -> str:
                try:
                    applied = inner()
                except ToolError as e:
                    return f"failed: {e}"
                except Exception as e:  # noqa: BLE001  a crashed write must not kill the turn
                    return f"error: {type(e).__name__}: {e}"
                return wrap_untrusted(name, applied) if untrusted else applied

            return dataclasses.replace(result, apply=apply)
        text = json.dumps(result, default=str)
        return wrap_untrusted(name, text) if untrusted else text

    def traced(self, name: str, args: dict) -> AbstractContextManager[Span]:
        private = lambda: self.db.hides_content(self.conv_id)
        return tool_span(name, args, private)

    def blocked(self, name: str) -> None:
        self.db.add_activity(
            "blocked", f"Blocked {name} after untrusted content", self.now(), self.conv_id
        )

    def tool_done(self, name: str) -> None:
        tool = REGISTRY.get(name)
        if tool is not None and tool.private:
            # finance data is now in the history: traces and extraction treat it apart
            self.db.mark_private(self.conv_id)


def run_turn(
    user_text: str,
    *,
    conv_id: str,
    db: Db,
    adapter: Adapter,
    ctx: ToolContext,
    approve: Callable[[PendingWrite], bool],
    on_event: Callable[[Event], None] = lambda e: None,
    now: Callable[[], datetime] = datetime.now,
    queue_risky: Callable[[str, dict, PendingWrite | None, bool], str] | None = None,
    hidden: frozenset[str] = frozenset(),
    attachments: list[dict] | None = None,
    message_saved: bool = False,
    stream: bool = False,
) -> str:
    """stream: answer text goes out as `delta` events while the model writes it (flag
    `streaming`, web chat only).
    message_saved: the web chat saved the user message in its turn claim (Db.start_turn);
    the terminal chat and loops leave it to this function.
    queue_risky set means headless (a loop): no one can answer, so every risky call becomes a
    card for the owner instead of running, remember included, and nothing is blocked."""
    private = lambda: db.hides_content(conv_id)
    with turn_span("chat turn", db.user_id, conv_id, user_text, private) as trace_id:
        ctx.db, ctx.conversation_id = db, conv_id
        system = {
            "role": "system",
            "content": build_system_prompt(
                ctx.data, ctx.today(), available(ctx.config),
                [t.name for t in visible_tools(ctx.config, [])],
            ),
        }  # fmt: skip
        start = len(db.messages(conv_id))  # this turn's user message lands at this index
        if message_saved:
            start -= 1  # already stored, last: the chat is claimed, nothing came after it
        else:
            user: dict = {"role": "user", "content": user_text}
            if attachments:  # references only; the model copy adds the files (server/attachments)
                user["attachments"] = list(attachments)
            db.add_message(conv_id, user, now())
        session = KaSession(
            db=db,
            ctx=ctx,
            conv_id=conv_id,
            start=start,
            stamp=_now_stamp(now(), ctx.data),
            hidden=hidden,
            trace_id=trace_id,
            asked=getattr(adapter, "model", ""),
            system=system,
            now=now,
        )
        # per turn: the next owner message starts clean. Attached files are outside text, like a
        # web page, so a turn that brings one starts tainted.
        return run_loop(
            session, adapter, approve=approve, on_event=on_event, queue_risky=queue_risky,
            tainted=bool(attachments), memory_blocked=REMEMBER_BLOCKED, stream=stream,
        )  # fmt: skip


def _now_stamp(moment: datetime, data) -> str:
    """The owner's local time for the model. Not in the system prompt (that stays cached all chat)."""
    zone = None
    name = data.profile.timezone if data is not None and data.profile else None
    if name:
        try:
            zone = ZoneInfo(name)
        except ZoneInfoNotFoundError:
            zone = None
    local = moment.astimezone(zone) if zone else moment.astimezone()
    return f"[Now: {local:%A %Y-%m-%d %H:%M} {local.tzname()}]"


def _with_now(messages: list[dict], index: int, stamp: str) -> list[dict]:
    """Prefix this turn's user message in the model copy only; the stored one is untouched."""
    out = list(messages)
    out[index] = {**out[index], "content": f"{stamp} {out[index]['content']}"}
    return out
