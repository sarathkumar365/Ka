"""The core loop against an in-memory session: no Db, no Config, no files."""

from contextlib import contextmanager
from dataclasses import dataclass, field

import pytest

from server.agent.core import (
    MAX_CALLS_PER_STEP,
    MAX_STEPS,
    AdapterError,
    PendingWrite,
    Reply,
    Step,
    ToolCall,
    run_loop,
)
from server.agent.core.loop import BLOCKED, FINAL_NOTE, MEMORY_BLOCKED, REPLY_STOPPED


class FakeAdapter:
    """Scripted replies; core tests need nothing from Ka's adapters package."""

    def __init__(self, replies: list[Reply]) -> None:
        self.replies = list(replies)
        self.calls: list[tuple[list[dict], list[dict], str | None]] = []

    def complete(self, messages: list[dict], tools: list[dict], tool_choice: str | None = None) -> Reply:
        self.calls.append((list(messages), tools, tool_choice))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class GreedyAdapter(FakeAdapter):
    """Asks for one more tool whenever it may; answers only when it gets no tools."""

    def __init__(self) -> None:
        super().__init__([])

    def complete(self, messages: list[dict], tools: list[dict], tool_choice: str | None = None) -> Reply:
        self.calls.append((list(messages), tools, tool_choice))
        if tool_choice == "none":
            return Reply(text="from what I found: x")
        return Reply(tool_calls=[ToolCall(f"c{len(self.calls)}", "lookup", "{}")])


@dataclass
class FakeTool:
    name: str
    risk: str = "safe"
    untrusted: bool = False
    approval: bool = False
    memory: bool = False


class _Span:
    def result(self, text: str) -> None:
        pass


@dataclass
class MemorySession:
    tools: dict[str, FakeTool]
    results: dict[str, object] = field(default_factory=dict)  # name -> str | PendingWrite
    earlier_untrusted: bool = False
    saved: list[dict] = field(default_factory=list)
    traced_names: list[str] = field(default_factory=list)
    blocked_names: list[str] = field(default_factory=list)

    def step(self) -> Step:
        return Step(
            messages=[{"role": "system", "content": "sys"}, *self.saved],
            tools=list(self.tools.values()),
            specs=[{"name": n} for n in self.tools],
            earlier_untrusted=self.earlier_untrusted,
        )

    def save(self, message: dict) -> int:
        self.saved.append(message)
        return len(self.saved)

    def run_tool(self, name: str, args: dict):
        return self.results.get(name, "ok")

    @contextmanager
    def traced(self, name: str, args: dict):
        self.traced_names.append(name)
        yield _Span()

    def blocked(self, name: str) -> None:
        self.blocked_names.append(name)

    def tool_done(self, name: str) -> None:
        pass


def _calls(*calls: tuple[str, str]) -> Reply:
    return Reply(tool_calls=[ToolCall(f"c{i}", name, args) for i, (name, args) in enumerate(calls)])


def _write(summary: str = "write x") -> PendingWrite:
    return PendingWrite(summary=summary, diff="+x", apply=lambda: "written")


def test_tool_round_trip_then_answer_without_ka():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    adapter = FakeAdapter([_calls(("lookup", '{"q": "x"}')), Reply(text="done")])
    assert run_loop(session, adapter, approve=lambda p: True) == "done"
    assert [m["role"] for m in session.saved] == ["assistant", "tool", "assistant"]
    assert session.traced_names == ["lookup"]


def test_approval_declined_is_told_to_the_model():
    session = MemorySession(tools={"write": FakeTool("write")}, results={"write": _write()})
    adapter = FakeAdapter([_calls(("write", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: False)
    assert session.saved[1]["content"] == "user declined; nothing was changed"


def test_approved_write_result_reaches_the_model():
    session = MemorySession(tools={"write": FakeTool("write")}, results={"write": _write()})
    adapter = FakeAdapter([_calls(("write", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True)
    assert session.saved[1]["content"] == "written"


def test_approve_that_raises_becomes_tool_text():
    session = MemorySession(tools={"write": FakeTool("write")}, results={"write": _write()})
    adapter = FakeAdapter([_calls(("write", "{}")), Reply(text="ok")])

    def approve(p):
        raise RuntimeError("x")

    assert run_loop(session, adapter, approve=approve) == "ok"
    assert session.saved[1]["content"] == "error: RuntimeError: x"


def test_risky_call_after_untrusted_read_is_blocked_and_logged():
    session = MemorySession(
        tools={
            "fetch": FakeTool("fetch", untrusted=True),
            "write": FakeTool("write", risk="risky"),
        }
    )
    adapter = FakeAdapter([_calls(("fetch", "{}"), ("write", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True)
    assert session.saved[2]["content"] == BLOCKED
    assert session.blocked_names == ["write"]


def test_memory_tool_refused_while_earlier_untrusted_in_view():
    session = MemorySession(
        tools={"remember": FakeTool("remember", risk="risky", memory=True)},
        earlier_untrusted=True,
    )
    adapter = FakeAdapter([_calls(("remember", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True)
    assert session.saved[1]["content"] == MEMORY_BLOCKED


def test_memory_refusal_text_comes_from_the_caller():
    session = MemorySession(
        tools={"remember": FakeTool("remember", risk="risky", memory=True)},
        earlier_untrusted=True,
    )
    adapter = FakeAdapter([_calls(("remember", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True, memory_blocked="use the card")
    assert session.saved[1]["content"] == "use the card"


def test_event_callback_that_raises_on_approval_becomes_tool_text():
    session = MemorySession(tools={"write": FakeTool("write", risk="risky")}, results={"write": _write()})

    def on_event(e):
        if e.kind == "approval":
            raise RuntimeError("closed")

    adapter = FakeAdapter([_calls(("write", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True, on_event=on_event)
    assert session.saved[1]["content"] == "error: RuntimeError: closed"


def test_bad_json_and_unknown_tool_are_fed_back():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    adapter = FakeAdapter([_calls(("lookup", "{"), ("nope", "{}")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True)
    contents = [m["content"] for m in session.saved if m["role"] == "tool"]
    assert contents == ["invalid JSON arguments", "error: unknown tool: nope"]


def test_headless_queue_gets_the_diff_for_an_approval_tool():
    session = MemorySession(
        tools={"write": FakeTool("write", risk="risky", approval=True)},
        results={"write": _write()},
    )
    queued: list[tuple] = []

    def queue(name, args, proposal, tainted):
        queued.append((name, args, proposal, tainted))
        return "queued"

    adapter = FakeAdapter([_calls(("write", '{"x": 1}')), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True, queue_risky=queue)
    assert queued[0][2].summary == "write x"
    assert session.saved[1]["content"] == "queued"


def test_malformed_queued_call_returns_error_and_queues_nothing():
    session = MemorySession(tools={"remember": FakeTool("remember", risk="risky", memory=True)})
    queued: list[tuple] = []
    adapter = FakeAdapter([_calls(("remember", "[1]")), Reply(text="ok")])
    run_loop(session, adapter, approve=lambda p: True, queue_risky=lambda *a: queued.append(a) or "queued")
    assert session.saved[1]["content"] == "invalid JSON arguments: expected an object"
    assert queued == []


def test_spent_budget_ends_with_a_final_answer_from_the_results():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    adapter = GreedyAdapter()
    events: list = []
    answer = run_loop(session, adapter, approve=lambda p: True, on_event=events.append)
    assert answer == "from what I found: x"
    assert session.traced_names == ["lookup"] * MAX_STEPS
    final_messages, final_tools, choice = adapter.calls[-1]
    assert final_tools == [{"name": "lookup"}] and choice == "none"  # tool blocks need tools defined
    assert final_messages[-1] == {"role": "user", "content": FINAL_NOTE}
    assert len(adapter.calls) == MAX_STEPS + 1  # no tool-call round past the budget
    assert session.saved[-2] == {"role": "tool", "tool_call_id": f"c{MAX_STEPS}", "content": "ok"}
    assert session.saved[-1]["content"] == answer
    assert FINAL_NOTE not in [m["content"] for m in session.saved]
    assert events[-1].kind == "answer"


def test_calls_past_the_per_step_cap_are_skipped_and_the_turn_goes_on():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    wide = _calls(*[("lookup", "{}")] * 10)
    adapter = FakeAdapter([wide, Reply(text="ok")])
    events: list = []
    assert run_loop(session, adapter, approve=lambda p: True, on_event=events.append) == "ok"
    contents = [m["content"] for m in session.saved if m["role"] == "tool"]
    skipped = "skipped: at most 8 tool calls per step; ask again for the rest"
    assert contents == ["ok"] * MAX_CALLS_PER_STEP + [skipped] * 2
    # a call that never ran is not reported as a result (chat would log it as Activity)
    assert len([e for e in events if e.kind == "tool_result"]) == MAX_CALLS_PER_STEP


def test_extra_calls_on_the_last_step_are_told_the_budget_is_used():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    steps = [_calls(("lookup", "{}"))] * (MAX_STEPS - 1) + [_calls(*[("lookup", "{}")] * 9)]
    run_loop(session, FakeAdapter([*steps, Reply(text="ok")]), approve=lambda p: True)
    assert session.saved[-2]["content"] == "skipped: tool budget for this question is used"


def test_final_call_that_fails_ends_with_the_stopped_text():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    greedy = [_calls(("lookup", "{}"))] * MAX_STEPS
    events: list = []
    adapter = FakeAdapter([*greedy, AdapterError("model call failed")])
    answer = run_loop(session, adapter, approve=lambda p: True, on_event=events.append)
    assert answer == "Stopped after 8 tool steps without an answer. Last step: lookup {}"
    assert session.saved[-1]["content"] == answer and events[-1].kind == "stopped"


def test_a_skipped_untrusted_read_does_not_block_a_risky_call():
    session = MemorySession(
        tools={"fetch": FakeTool("fetch", untrusted=True), "write": FakeTool("write", risk="risky")}
    )
    wide = _calls(("write", "{}"), *[("write", "{}")] * 7, ("fetch", "{}"))  # fetch is call 9
    run_loop(session, FakeAdapter([wide, Reply(text="ok")]), approve=lambda p: True)
    assert session.blocked_names == []


class StreamingAdapter(FakeAdapter):
    """Streams each scripted reply's text in 4-character pieces. A (text, error) pair streams
    the text, then raises the error."""

    def complete(self, messages, tools, tool_choice=None, on_text=None) -> Reply:
        self.calls.append((list(messages), tools, tool_choice))
        item = self.replies.pop(0)
        text, error = item if isinstance(item, tuple) else (item.text, None)
        for i in range(0, len(text or ""), 4):
            on_text(text[i : i + 4])
        if error:
            raise error
        return item


def test_stream_deltas_join_to_answer():
    events = []
    session = MemorySession(tools={})
    adapter = StreamingAdapter([Reply(text="Hello there, friend.")])
    run_loop(session, adapter, approve=lambda p: True, on_event=events.append, stream=True)
    deltas = "".join(e.data["text"] for e in events if e.kind == "delta")
    answer = next(e for e in events if e.kind == "answer")
    assert deltas == answer.data["text"] == "Hello there, friend."


def test_stream_tool_step_ends_with_draft_end():
    events = []
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    first = Reply(text="Let me check.", tool_calls=[ToolCall("c1", "lookup", "{}")])
    adapter = StreamingAdapter([first, Reply(text="Done.")])
    run_loop(session, adapter, approve=lambda p: True, on_event=events.append, stream=True)
    kinds = [e.kind for e in events]
    assert kinds.index("delta") < kinds.index("draft_end") < kinds.index("tool_call")


def test_stream_failure_saves_partial_with_note_and_raises():
    session = MemorySession(tools={})
    adapter = StreamingAdapter([("Half a", AdapterError("dropped"))])
    with pytest.raises(AdapterError):
        run_loop(session, adapter, approve=lambda p: True, stream=True)
    assert session.saved[-1] == {
        "role": "assistant", "content": "Half a\n\n" + REPLY_STOPPED, "model": ""
    }  # fmt: skip


def test_stream_final_call_that_shows_text_then_asks_for_tools_keeps_the_text():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    greedy = [_calls(("lookup", "{}"))] * MAX_STEPS
    final = Reply(text="Here is what I", tool_calls=_calls(("lookup", "{}")).tool_calls)
    events: list = []
    adapter = StreamingAdapter([*greedy, final])
    run_loop(session, adapter, approve=lambda p: True, on_event=events.append, stream=True)
    assert session.saved[-1]["content"] == f"Here is what I\n\n{REPLY_STOPPED}"  # matches the screen
    assert events[-1].kind == "stopped"


def test_stream_any_failure_after_text_saves_the_partial():
    session = MemorySession(tools={})
    adapter = StreamingAdapter([("Half a reply", RuntimeError("odd chunk"))])
    with pytest.raises(RuntimeError):
        run_loop(session, adapter, approve=lambda p: True, on_event=lambda e: None, stream=True)
    assert session.saved[-1]["content"] == "Half a reply\n\n" + REPLY_STOPPED
