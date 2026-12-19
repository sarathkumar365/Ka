"""The core loop against an in-memory session: no Db, no Config, no files."""

from contextlib import contextmanager
from dataclasses import dataclass, field

from server.agent.adapters.fake import FakeAdapter
from server.agent.core import PendingWrite, Reply, Step, ToolCall, run_loop
from server.agent.core.loop import BLOCKED, REMEMBER_BLOCKED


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
    assert session.saved[1]["content"] == REMEMBER_BLOCKED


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
