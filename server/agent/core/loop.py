"""The agent loop: model call, tools, approval, repeat. Stdlib only; the system around it plugs in
through `Session`, so the loop never learns where messages, tools or traces live."""

import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import Literal, Protocol

from .types import Adapter, AdapterError, PendingWrite, Reply, ToolCall, ToolInfo

MAX_STEPS = 8  # model replies that ask for tools, per question; parallel calls are one step
MAX_CALLS_PER_STEP = 8  # calls run from one reply
FINAL_NOTE = (
    "The tool budget for this question is used. "
    "Answer now from the tool results above, and say plainly what is still unknown."
)
STEP_SKIPPED = f"skipped: at most {MAX_CALLS_PER_STEP} tool calls per step; ask again for the rest"
BUDGET_SKIPPED = "skipped: tool budget for this question is used"
BLOCKED = "blocked: untrusted content was read this turn; ask the owner to confirm in a new message"
REPLY_STOPPED = "_(The reply stopped before it finished.)_"  # ends a saved half-streamed reply
MEMORY_BLOCKED = (  # the caller names its own way out (Ka: a tool that queues a card)
    "blocked: outside text from earlier in this conversation is still in view; "
    "ask the owner to confirm in a new message"
)


@dataclass
class Event:
    # delta: a piece of answer text as it streams. draft_end: the text streamed in this step came
    # before tool calls, so it was a lead-in, not the answer.
    kind: Literal["tool_call", "tool_result", "approval", "answer", "stopped", "delta", "draft_end"]
    data: dict = field(default_factory=dict)


@dataclass
class Step:
    messages: list[dict]  # model-ready, system message first
    tools: list[ToolInfo]  # what the model may call this step
    specs: list[dict]  # their JSON specs, passed to Adapter.complete
    earlier_untrusted: bool  # outside text from earlier turns is still in the input


class Span(Protocol):
    def result(self, text: str) -> None: ...


class Session(Protocol):
    def step(self) -> Step: ...
    def save(self, message: dict) -> int: ...  # returns the stored message id
    def run_tool(self, name: str, args: dict) -> str | PendingWrite: ...  # never raises
    def traced(self, name: str, args: dict) -> AbstractContextManager[Span]: ...
    def blocked(self, name: str) -> None: ...  # a risky call was refused
    def tool_done(self, name: str) -> None: ...  # after every call to a known tool


def _args(call: ToolCall) -> dict | str:
    """Parsed arguments, or the error text the model gets back instead."""
    try:
        args = json.loads(call.arguments or "{}")
    except json.JSONDecodeError:
        return "invalid JSON arguments"
    if not isinstance(args, dict):
        return "invalid JSON arguments: expected an object"
    return args


def _execute(session: Session, call: ToolCall, approve, emit) -> str:
    args = _args(call)
    if isinstance(args, str):
        return args
    emit(Event("tool_call", {"name": call.name, "args": args}))
    with session.traced(call.name, args) as span:
        text = _run(session, call.name, args, approve, emit)
        span.result(text)
    return text


def _run(session: Session, name: str, args: dict, approve, emit) -> str:
    result = session.run_tool(name, args)
    if not isinstance(result, PendingWrite):
        return result
    try:  # a failing event sink or approval must not kill the turn; the model sees why
        emit(Event("approval", {"summary": result.summary, "diff": result.diff}))
        if not approve(result):
            return "user declined; nothing was changed"
    except Exception as e:  # noqa: BLE001
        return f"error: {type(e).__name__}: {e}"
    return result.apply()  # the session's apply never raises: the harness turns failures into text


def _queue(session: Session, call: ToolCall, tool: ToolInfo, queue_risky, tainted: bool) -> str:
    args = _args(call)
    if isinstance(args, str):
        return args
    proposal = None
    if tool.approval:  # build the diff now; the owner sees it on the card
        built = session.run_tool(call.name, args)
        if isinstance(built, str):  # the tool failed: the model sees why
            return built
        proposal = built
    return queue_risky(call.name, args, proposal, tainted)


def run_loop(
    session: Session,
    adapter: Adapter,
    *,
    approve: Callable[[PendingWrite], bool],
    on_event: Callable[[Event], None] = lambda e: None,
    queue_risky: Callable[[str, dict, PendingWrite | None, bool], str] | None = None,
    tainted: bool = False,
    memory_blocked: str = MEMORY_BLOCKED,
    stream: bool = False,
) -> str:
    """queue_risky set means headless (a loop): no one can answer, so every risky call becomes a
    card for the owner instead of running, memory tools included, and nothing is blocked.
    tainted: outside text came in with this turn (an attached file), so it starts tainted.
    memory_blocked: what a memory tool gets back while earlier outside text is in view.
    stream: answer text goes out as `delta` events while the model writes it."""
    steps = 0
    last = ""
    while True:
        step = session.step()
        reply, streamed = _call(session, adapter, step.messages, step.specs, None, on_event, stream)
        tools = {t.name: t for t in step.tools}
        message_id = session.save(_assistant(reply))
        if not reply.tool_calls:
            text = reply.text or "(no answer)"
            on_event(Event("answer", {"text": text, "message_id": message_id}))
            return text
        steps += 1
        if streamed:
            on_event(Event("draft_end"))
        run = reply.tool_calls[:MAX_CALLS_PER_STEP]
        # A risky call is blocked once outside text was read this turn, or when another call in
        # the same reply reads some (the model may have planned both before seeing it). Only
        # calls that will run count. A call never taints itself, so an untrusted risky tool
        # like a statement import still runs.
        readers = {c.id for c in run if c.name in tools and tools[c.name].untrusted}
        for c in run:
            last = f"{c.name} {c.arguments}"
            tool = tools.get(c.name)
            if tool is None:  # not loaded, flagged off or made up: the model must not reach it
                result = f"error: unknown tool: {c.name}"
            else:
                others_read = tainted or bool(readers - {c.id})
                # Outside text from earlier turns stays in the model input, so a planted line
                # could still steer a memory tool a turn later.
                stale = tool.memory and step.earlier_untrusted
                risky = tool.risk == "risky"
                if risky and queue_risky is not None:
                    on_event(Event("tool_call", {"name": c.name, "args": {}}))
                    result = _queue(session, c, tool, queue_risky, others_read or stale)
                elif risky and (others_read or stale):
                    result = BLOCKED if others_read else memory_blocked
                    session.blocked(c.name)
                else:
                    result = _execute(session, c, approve, on_event)
                    tainted = tainted or tool.untrusted
                session.tool_done(c.name)
            on_event(Event("tool_result", {"name": c.name, "result": result}))
            session.save({"role": "tool", "tool_call_id": c.id, "content": result})
        # A skipped call never ran: its tool message keeps the history valid, but no tool_result
        # event goes out, so nothing reports it as done. On the last step, "ask again" would only
        # meet the budget.
        skip = BUDGET_SKIPPED if steps == MAX_STEPS else STEP_SKIPPED
        for c in reply.tool_calls[MAX_CALLS_PER_STEP:]:
            session.save({"role": "tool", "tool_call_id": c.id, "content": skip})
        if steps == MAX_STEPS:  # straight to the no-tools call: another tool round would be wasted
            return _final(session, adapter, on_event, last, stream)


def _call(
    session: Session,
    adapter: Adapter,
    messages: list[dict],
    specs: list[dict],
    tool_choice: str | None,
    on_event: Callable[[Event], None],
    stream: bool,
    shown: list[str] | None = None,
) -> tuple[Reply, bool]:
    """One model call. Streaming, the text goes out as it arrives; if the call then fails, the
    text already shown is saved with a note, so a reopened chat shows what was seen, and the
    error goes up. Returns the reply and whether any text was streamed; `shown` collects the
    pieces for a caller that must know after a failure."""
    if not stream:
        return adapter.complete(messages, specs, tool_choice), False
    shown = [] if shown is None else shown

    def on_text(piece: str) -> None:
        shown.append(piece)
        on_event(Event("delta", {"text": piece}))

    try:
        reply = adapter.complete(messages, specs, tool_choice, on_text=on_text)
    except Exception:  # any failure: what the reader saw stays saved, then the error goes up
        if shown:
            model = getattr(adapter, "model", "")
            text = "".join(shown) + "\n\n" + REPLY_STOPPED
            session.save({"role": "assistant", "content": text, "model": model})
        raise
    return reply, bool(shown)


def _assistant(reply: Reply) -> dict:
    """The stored assistant message, in OpenAI's `tool_calls` shape."""
    text = reply.text if reply.tool_calls else (reply.text or "(no answer)")
    message: dict = {"role": "assistant", "content": text, "model": reply.model}
    if reply.reasoning_details:  # opaque blocks, stored as returned; never shown or traced
        message["reasoning_details"] = reply.reasoning_details
    if reply.tool_calls:
        message["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
            for c in reply.tool_calls
        ]
    return message


def _final(
    session: Session,
    adapter: Adapter,
    on_event: Callable[[Event], None],
    last: str,
    stream: bool = False,
) -> str:
    """The budget is spent: one last call where the model may not call tools, so it answers from
    what it has. The specs still go out (providers refuse tool blocks in the history without
    them) with tool_choice "none". The note is a user message, sent and never saved. An empty
    reply, one that still asks for tools, or an AdapterError gets the canned stopped text.
    Streaming, text already shown is never replaced by the canned text: on an error it goes up;
    on an unusable reply the shown text is saved with the stopped note."""
    step = session.step()
    note = {"role": "user", "content": FINAL_NOTE}
    shown: list[str] = []
    try:
        reply, _ = _call(
            session, adapter, step.messages + [note], step.specs, "none", on_event, stream, shown
        )
    except AdapterError:
        if shown:  # the half reply is saved and on screen: the canned text would follow it
            raise
        reply = Reply()
    if reply.text and reply.text.strip() and not reply.tool_calls:
        message_id = session.save(_assistant(reply))
        on_event(Event("answer", {"text": reply.text, "message_id": message_id}))
        return reply.text
    answer = f"Stopped after {MAX_STEPS} tool steps without an answer. Last step: {last}"
    # Text already on screen stays as the saved reply, with the stopped note, so a reload shows
    # what the reader saw; the canned text goes out as the notice beside it.
    seen = "".join(shown)
    if seen.strip():
        model = getattr(adapter, "model", "")
        message_id = session.save(
            {"role": "assistant", "content": f"{seen}\n\n{REPLY_STOPPED}", "model": model}
        )
    else:
        message_id = session.save({"role": "assistant", "content": answer})
    on_event(Event("stopped", {"text": answer, "message_id": message_id}))
    return answer
