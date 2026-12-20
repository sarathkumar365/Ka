"""The core loop against an in-memory session: no Db, no Config, no files."""

from contextlib import contextmanager
from dataclasses import dataclass, field

from server.agent.core import (
    MAX_CALLS_PER_STEP,
    MAX_STEPS,
    PendingWrite,
    Reply,
    Step,
    ToolCall,
    run_loop,
)
from server.agent.core.loop import BLOCKED, FINAL_NOTE, MEMORY_BLOCKED


class FakeAdapter:
    """Scripted replies; core tests need nothing from Ka's adapters package."""

    def __init__(self, replies: list[Reply]) -> None:
        self.replies = list(replies)
        self.calls: list[tuple[list[dict], list[dict]]] = []

    def complete(self, messages: list[dict], tools: list[dict]) -> Reply:
        self.calls.append((list(messages), tools))
        return self.replies.pop(0)


class GreedyAdapter(FakeAdapter):
    """Asks for one more tool whenever it may; answers only when it gets no tools."""

    def __init__(self) -> None:
        super().__init__([])

    def complete(self, messages: list[dict], tools: list[dict]) -> Reply:
        self.calls.append((list(messages), tools))
        if not tools:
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
    final_messages, final_tools = adapter.calls[-1]
    assert final_tools == []
    assert final_messages[-1] == {"role": "system", "content": FINAL_NOTE}
    assert session.saved[-2]["content"] == "skipped: tool budget for this question is used"
    assert session.saved[-1]["content"] == answer
    assert FINAL_NOTE not in [m["content"] for m in session.saved]
    assert events[-1].kind == "answer"


def test_calls_past_the_per_step_cap_are_skipped_and_the_turn_goes_on():
    session = MemorySession(tools={"lookup": FakeTool("lookup")})
    wide = _calls(*[("lookup", "{}")] * 10)
    adapter = FakeAdapter([wide, Reply(text="ok")])
    assert run_loop(session, adapter, approve=lambda p: True) == "ok"
    contents = [m["content"] for m in session.saved if m["role"] == "tool"]
    skipped = "skipped: at most 8 tool calls per step; ask again for the rest"
    assert contents == ["ok"] * MAX_CALLS_PER_STEP + [skipped] * 2
