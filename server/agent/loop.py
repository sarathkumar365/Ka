"""The agent loop: model call, tools, approval, repeat. Knows only interfaces, never a provider."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from server.agent.core import Adapter, ToolCall
from server.attachments.expand import expand, has_attachments
from server.store.db import Db
from server.toolkits.base import available, visible_tools
from server.tracing import tool_span, turn_span

from .context import (  # wrap_untrusted re-exported: tests import it from here
    REMOVED,
    compact_history,
    conversation_read_untrusted,
    thinking_for,
    wrap_untrusted,
)
from .prompt import build_system_prompt
from .tools import REGISTRY, PendingWrite, ToolContext, ToolError, run_tool
from .tools.registry import tool_specs

MAX_TOOL_CALLS = 10
BLOCKED = "blocked: untrusted content was read this turn; ask the owner to confirm in a new message"
REMEMBER_BLOCKED = (
    "blocked: outside text from earlier in this conversation is still in view; "
    "use propose_memory so the owner approves it"
)


@dataclass
class Event:
    kind: Literal["tool_call", "tool_result", "approval", "answer", "stopped"]
    data: dict = field(default_factory=dict)


def _execute(
    call: ToolCall, ctx: ToolContext, approve: Callable[[PendingWrite], bool], emit
) -> str:
    try:
        args = json.loads(call.arguments or "{}")
    except json.JSONDecodeError:
        return "invalid JSON arguments"
    if not isinstance(args, dict):
        return "invalid JSON arguments: expected an object"
    emit(Event("tool_call", {"name": call.name, "args": args}))
    private = lambda: ctx.db is not None and ctx.db.hides_content(ctx.conversation_id)
    with tool_span(call.name, args, private) as span:
        text = _run(call, args, ctx, approve, emit)
        span.result(text)
    return text


def _run(call: ToolCall, args: dict, ctx: ToolContext, approve, emit) -> str:
    try:
        result = run_tool(call.name, args, ctx)
        if isinstance(result, PendingWrite):
            emit(Event("approval", {"summary": result.summary, "diff": result.diff}))
            if not approve(result):
                return "user declined; nothing was changed"
            try:
                applied = result.apply()
            except ToolError as e:
                return f"failed: {e}"
            tool = REGISTRY.get(call.name)
            return wrap_untrusted(call.name, applied) if tool is not None and tool.untrusted else applied
        text = json.dumps(result, default=str)
        tool = REGISTRY.get(call.name)
        return wrap_untrusted(call.name, text) if tool is not None and tool.untrusted else text
    except ToolError as e:
        return f"error: {e}"
    except Exception as e:  # noqa: BLE001  a broken tool must not kill the turn; the model sees the failure
        return f"error: {type(e).__name__}: {e}"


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
) -> str:
    """message_saved: the web chat saved the user message in its turn claim (Db.start_turn);
    the terminal chat and loops leave it to this function.
    queue_risky set means headless (a loop): no one can answer, so every risky call becomes a
    card for the owner instead of running, remember included, and nothing is blocked."""
    private = lambda: db.hides_content(conv_id)
    with turn_span("chat turn", db.user_id, conv_id, user_text, private) as trace_id:
        return _turn(
            user_text, conv_id, db, adapter, ctx, approve, on_event, now, queue_risky, hidden,
            trace_id, attachments or [], message_saved,
        )  # fmt: skip


def _queue(c: ToolCall, ctx: ToolContext, queue_risky, tainted: bool) -> str:
    try:
        args = json.loads(c.arguments or "{}")
    except json.JSONDecodeError:
        return "invalid JSON arguments"
    if not isinstance(args, dict):
        return "invalid JSON arguments: expected an object"
    tool = REGISTRY[c.name]
    proposal = None
    if tool.approval:  # build the diff now; the owner sees it on the card
        try:
            proposal = run_tool(c.name, args, ctx)
        except ToolError as e:
            return f"error: {e}"
        except Exception as e:  # noqa: BLE001  a broken tool must not kill a loop run
            return f"error: {type(e).__name__}: {e}"
    return queue_risky(c.name, args, proposal, tainted)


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


def _turn(
    user_text, conv_id, db, adapter, ctx, approve, on_event, now, queue_risky, hidden=frozenset(),
    trace_id=None, attachments=(), message_saved=False,
) -> str:
    ctx.db, ctx.conversation_id = db, conv_id
    system = {
        "role": "system",
        "content": build_system_prompt(
            ctx.data, ctx.today(), available(ctx.config),
            [t.name for t in visible_tools(ctx.config, [])],
        ),
    }
    start = len(db.messages(conv_id))  # this turn's user message lands at this index
    if message_saved:
        start -= 1  # already stored, last: the chat is claimed, nothing came after it
    else:
        user: dict = {"role": "user", "content": user_text}
        if attachments:  # references only; the model copy adds the files (server/attachments)
            user["attachments"] = list(attachments)
        db.add_message(conv_id, user, now())
    stamp = _now_stamp(now(), ctx.data)
    used = 0
    # per turn: the next owner message starts clean. Attached files are outside text, like a
    # web page, so a turn that brings one starts tainted.
    tainted = bool(attachments)
    image_cache: dict[str, dict] = {}  # every model call of this turn resends the same images
    last = ""
    while True:
        visible = [  # load_toolkit adds more; a loop run hides some
            t for t in visible_tools(ctx.config, db.loaded_toolkits(conv_id)) if t.name not in hidden
        ]
        names = {t.name for t in visible}
        history = compact_history(db.messages(conv_id), start)
        asked = getattr(adapter, "model", "")  # the model asked first: images and thinking follow it
        # expand runs whenever refs exist, flag on or off: an unknown message key fails the call
        model_copy = expand(
            _with_now(history, start, stamp), db, ctx.config, asked, ctx.catalog, image_cache
        )
        reply = adapter.complete([system, *thinking_for(model_copy, asked)], tool_specs(visible))
        # Statement text and movie data from earlier turns stay in the model input (only web
        # results are compacted), so a planted line could still steer remember a turn later.
        in_view = conversation_read_untrusted(
            [m for m in history if m.get("content") != REMOVED]
        ) or has_attachments(history[:start])  # files from earlier turns are still in the input
        text = reply.text if reply.tool_calls else (reply.text or "(no answer)")
        message: dict = {"role": "assistant", "content": text, "model": reply.model}
        if reply.reasoning_details:  # opaque blocks, stored as returned; never shown or traced
            message["reasoning_details"] = reply.reasoning_details
        if reply.tool_calls:
            message["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": c.arguments},
                }
                for c in reply.tool_calls
            ]
        message_id = db.add_message(conv_id, message, now(), trace_id)
        if not reply.tool_calls:
            answer = text
            on_event(Event("answer", {"text": answer, "message_id": message_id}))
            return answer
        refused = False
        # A risky call is blocked once outside text was read this turn, or when another call in
        # the same reply reads some (the model may have planned both before seeing it). A call
        # never taints itself, so an untrusted risky tool like a statement import still runs.
        readers = {c.id for c in reply.tool_calls if c.name in names and REGISTRY[c.name].untrusted}
        for c in reply.tool_calls:
            if used >= MAX_TOOL_CALLS:
                refused, result = True, "step limit reached; no more tool calls this question"
            else:
                used += 1
                last = f"{c.name} {c.arguments}"
                tool = REGISTRY.get(c.name)
                risky = tool is not None and tool.risk == "risky"
                stale = c.name == "remember" and in_view
                if c.name in names and risky and queue_risky is not None:
                    on_event(Event("tool_call", {"name": c.name, "args": {}}))
                    result = _queue(c, ctx, queue_risky, bool(tainted or readers - {c.id} or stale))
                elif c.name in names and risky and (tainted or readers - {c.id} or stale):
                    result = BLOCKED if tainted or readers - {c.id} else REMEMBER_BLOCKED
                    db.add_activity(
                        "blocked", f"Blocked {c.name} after untrusted content", now(), conv_id
                    )
                elif c.name in names:
                    result = _execute(c, ctx, approve, on_event)
                    tainted = tainted or (tool is not None and tool.untrusted)
                else:  # not loaded, flagged off or made up: the model must not reach it
                    result = f"error: unknown tool: {c.name}"
                if tool is not None and tool.private:
                    # finance data is now in the history: traces and extraction treat it apart
                    db.mark_private(conv_id)
                on_event(Event("tool_result", {"name": c.name, "result": result}))
            db.add_message(
                conv_id, {"role": "tool", "tool_call_id": c.id, "content": result}, now()
            )
        if refused:
            answer = (
                f"Stopped after {MAX_TOOL_CALLS} tool calls without an answer. Last step: {last}"
            )
            message_id = db.add_message(
                conv_id, {"role": "assistant", "content": answer}, now(), trace_id
            )
            on_event(Event("stopped", {"text": answer, "message_id": message_id}))
            return answer
