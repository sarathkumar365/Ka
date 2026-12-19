# Agent Core Split Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the agent loop into a stdlib-only core package (`server/agent/core/`) and a Ka harness (`server/agent/turn.py`), with no behaviour change.

**Architecture:** The core owns the loop and the types it speaks in. It talks to the outside through one `Session` protocol: the harness builds each step's model input, saves messages, runs tools, traces them. `run_turn` keeps its signature and moves to `turn.py`; every caller changes one import.

**Tech Stack:** Python 3.12, pytest, ruff. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-19-agent-core-split-design.md`

## Global Constraints

- Files in `server/agent/core/` import only the standard library and `server.agent.core`. No `server.*` outside core, no pydantic, no openai.
- No behaviour change: every `Event` kind and its data, every stored message shape, every error string and every trace stays as it is today.
- No re-exports left behind: every importer of a moved name imports it from its new home. `server/agent/adapters/base.py` and `server/agent/loop.py` are deleted.
- `run_turn`'s parameters and return value stay exactly as they are.
- Root fixes only: no wrappers or shims around the old modules. Before editing, list the files and callers affected.
- Each task updates the `context/flows/` docs its change touches, in the same commit, and `context/index.md` source lists.
- Tests: one per risky behaviour. Existing tests change only import paths.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Event order and data seen by the web stream (`tool_call`, `approval`, `tool_result`, `answer`, `stopped`) — pinned by the existing `tests/api/test_chat*.py` running unchanged (Task 3).
2. The tool span still nests under the turn span, with private chats hidden — pinned by `tests/test_tracing.py` unchanged (Task 3).
3. A headless loop run with an approval tool builds the diff before queueing — pinned by `tests/loops/test_agent_task.py` unchanged (Task 3).
4. An approved write whose `apply` raises `ToolError` reports `failed: ...` and never raises — pinned by `test_approved_write_that_fails_is_reported_not_raised` unchanged (Task 3).
5. A reply calling a memory tool while outside text from an earlier turn is in view gets `REMEMBER_BLOCKED` — core test (Task 2), and `tests/agent/test_taint.py` unchanged (Task 3).

---

### Task 1: Core types

Move the provider-neutral types into core. Nothing else moves yet.

**Files:**
- Create: `server/agent/core/__init__.py`, `server/agent/core/types.py`
- Delete: `server/agent/adapters/base.py`
- Modify: `server/agent/adapters/{__init__,fake,fallback,openai_compat}.py`, `server/agent/tools/registry.py`, `server/agent/tools/__init__.py`, `server/agent/loop.py`, every importer found by `grep -rln 'agent.adapters\|from \.adapters\|from \.base' server tests`
- Test: `tests/agent/core/test_boundary.py`
- Docs: `context/index.md` (models and ask-question rows name `adapters/base.py`), `context/flows/models/index.md` if it names `base.py`

**Interfaces:**
- Produces, in `server/agent/core/types.py`: `Adapter`, `Reply`, `ToolCall`, `Usage`, `AdapterError`, `SOMETHING_WENT_WRONG` (bodies unchanged from `adapters/base.py`); `PendingWrite` (unchanged from `tools/registry.py`); and

```python
class ToolInfo(Protocol):
    name: str
    risk: str          # "safe" | "risky"
    untrusted: bool
    approval: bool
    memory: bool       # refused while outside text from earlier turns is in view
```

- Produces: `tool_specs(tools) -> list[dict]` now lives in `server/agent/tools/registry.py` (body unchanged).
- `server/agent/core/__init__.py` exports the names above. `server/agent/adapters/__init__.py` exports only adapter classes and `build_adapter`.
- `server/agent/tools/__init__.py` keeps exporting `PendingWrite` because the registry's public API returns it (registry imports it from core).

- [ ] **Step 1: Write the failing boundary test** `tests/agent/core/test_boundary.py` (plus empty `tests/agent/core/__init__.py` if the tests tree uses them)

```python
def test_core_imports_only_stdlib_and_itself():
    # ast-parse every .py under server/agent/core; collect Import/ImportFrom module names
    # (resolve relative imports to server.agent.core). Allowed: names in sys.stdlib_module_names,
    # and server.agent.core*. Assert the set of anything else is empty.
    assert offenders == set()

def test_core_exports_the_loop_types():
    from server.agent.core import Adapter, AdapterError, PendingWrite, Reply, ToolCall, ToolInfo, Usage
```

- [ ] **Step 2: Run it** — `uv run pytest tests/agent/core -q`. Expected: FAIL, `No module named 'server.agent.core'`.

- [ ] **Step 3: Create `core/types.py` and `core/__init__.py`; delete `adapters/base.py`; move `PendingWrite` out of the registry and `tool_specs` into it; rewrite every import to the new home.** Mixed imports split: `from server.agent.adapters import FakeAdapter, Reply` becomes two lines.

- [ ] **Step 4: Run** — `uv run pytest -q` and `uv run ruff check .`. Expected: all pass, ruff clean, `grep -rn 'adapters.base\|adapters import .*\(Reply\|ToolCall\|Usage\|AdapterError\|Adapter\b\)' server tests` prints nothing.

- [ ] **Step 5: Update the doc source lists and commit**

```bash
git add -A server tests context
git commit -m "refactor(agent): provider-neutral types move to server/agent/core"
```

---

### Task 2: Core loop

The loop, written against a `Session` protocol, tested with an in-memory session. Not wired into Ka yet.

**Files:**
- Create: `server/agent/core/loop.py`
- Modify: `server/agent/core/__init__.py` (export the new names)
- Test: `tests/agent/core/test_core_loop.py`
- Docs: create `context/flows/agent-core.md` (flow-docs template: summary, mermaid, worked example with the in-memory session, failure cases, link to `interview/agent-core.interview.md` — create that file with 3 questions); add its row to `context/index.md`

**Interfaces:**
- Consumes: `server.agent.core.types` from Task 1.
- Produces, in `server/agent/core/loop.py`:

```python
MAX_TOOL_CALLS = 10
BLOCKED = "blocked: untrusted content was read this turn; ask the owner to confirm in a new message"
REMEMBER_BLOCKED = (
    "blocked: outside text from earlier in this conversation is still in view; "
    "use propose_memory so the owner approves it"
)

@dataclass
class Event:  # unchanged from server/agent/loop.py
    kind: Literal["tool_call", "tool_result", "approval", "answer", "stopped"]
    data: dict = field(default_factory=dict)

@dataclass
class Step:
    messages: list[dict]      # model-ready, system message first
    tools: list[ToolInfo]     # what the model may call this step
    specs: list[dict]         # their JSON specs, passed to Adapter.complete
    earlier_untrusted: bool   # outside text from earlier turns is still in the input

class Span(Protocol):
    def result(self, text: str) -> None: ...

class Session(Protocol):
    def step(self) -> Step: ...
    def save(self, message: dict) -> int: ...  # returns the stored message id
    def run_tool(self, name: str, args: dict) -> str | PendingWrite: ...  # never raises
    def traced(self, name: str, args: dict) -> AbstractContextManager[Span]: ...
    def blocked(self, name: str) -> None: ...   # a risky call was refused
    def tool_done(self, name: str) -> None: ... # after every call to a known tool

def run_loop(
    session: Session,
    adapter: Adapter,
    *,
    approve: Callable[[PendingWrite], bool],
    on_event: Callable[[Event], None] = lambda e: None,
    queue_risky: Callable[[str, dict, PendingWrite | None, bool], str] | None = None,
    tainted: bool = False,
) -> str
```

`run_loop` is today's `_turn` body from `while True:` on, with every Ka call replaced by a `Session` call: `session.step()` replaces the tool, history, expand and thinking lines; `session.save` replaces `db.add_message` (same message dicts: `model`, `reasoning_details`, `tool_calls`, tool results, the step-limit answer); `session.run_tool` replaces `run_tool` plus its error and untrusted wrapping; `session.traced` replaces `tool_span`; `session.blocked` replaces `db.add_activity("blocked", ...)`; `session.tool_done` replaces the `tool.private` check. The guard reads labels off `step.tools` by name; `stale` becomes `tool.memory and step.earlier_untrusted`. `_queue` stays in core and builds the proposal with `session.run_tool` when `tool.approval`; a `str` back from it is returned as the result. Error strings stay byte-identical (`invalid JSON arguments`, `invalid JSON arguments: expected an object`, `error: unknown tool: <name>`, `user declined; nothing was changed`, `step limit reached; no more tool calls this question`, `Stopped after 10 tool calls without an answer. Last step: <name> <args>`, `(no answer)`).

- [ ] **Step 1: Write the failing tests** with a `MemorySession` (a list of messages, a dict of fake tools with the five `ToolInfo` labels, a `traced` that records names) and `FakeAdapter`:

```python
def test_tool_round_trip_then_answer_without_ka():
    # adapter replies: tool call "lookup" {"q": "x"}, then text "done"
    assert run_loop(session, adapter, approve=lambda p: True) == "done"
    assert [m["role"] for m in session.saved] == ["assistant", "tool", "assistant"]
    assert session.traced_names == ["lookup"]

def test_approval_declined_is_told_to_the_model():
    # tool "write" returns PendingWrite; approve=lambda p: False
    assert session.saved[1]["content"] == "user declined; nothing was changed"

def test_risky_call_after_untrusted_read_is_blocked_and_logged():
    # one reply calls untrusted "fetch" then risky "write"
    assert session.saved[2]["content"] == BLOCKED
    assert session.blocked_names == ["write"]

def test_memory_tool_refused_while_earlier_untrusted_in_view():
    # step.earlier_untrusted=True, reply calls risky memory tool "remember"
    assert session.saved[1]["content"] == REMEMBER_BLOCKED

def test_bad_json_and_unknown_tool_are_fed_back():
    # arguments "{" and name "nope"
    assert contents == ["invalid JSON arguments", "error: unknown tool: nope"]

def test_headless_queue_gets_the_diff_for_an_approval_tool():
    # queue_risky records (name, args, proposal, tainted); tool "write" has approval=True
    assert queued[0][2].summary == "write x"
```

- [ ] **Step 2: Run** — `uv run pytest tests/agent/core -q`. Expected: FAIL, `cannot import name 'run_loop'`.

- [ ] **Step 3: Implement `server/agent/core/loop.py`** as specified above.

- [ ] **Step 4: Run** — `uv run pytest tests/agent/core -q` and `uv run ruff check .`. Expected: all pass, including the boundary test.

- [ ] **Step 5: Write the flow doc, add the index row, commit**

```bash
git add server/agent/core tests/agent/core context
git commit -m "feat(agent): stdlib-only core loop behind a Session protocol"
```

---

### Task 3: Ka harness

Wire Ka into the core. Delete the old loop.

**Files:**
- Create: `server/agent/turn.py`
- Delete: `server/agent/loop.py`
- Modify: `server/agent/tools/registry.py` (`Tool.memory: bool = False`, `tool(..., memory: bool = False)`), `server/toolkits/core/write.py` (`remember` gets `memory=True`), `server/chat.py`, `server/api/chat.py`, `server/loops/agent_task.py`, and the tests that import `server.agent.loop`: `tests/test_tracing.py`, `tests/agent/{test_loop,test_loop_reasoning,test_outbound_guard,test_taint}.py`, `tests/attachments/test_expand.py`, `tests/loops/test_agent_task.py`, `tests/evals/harness.py`, `tests/toolkits/test_toolkits.py`
- Docs: `context/flows/ask-question.md` (steps 1-2 name `loop.run_turn`; describe harness plus core and link `agent-core.md`), `context/flows/tracing.md`, `context/flows/toolkits.md`, `context/flows/chat/index.md`, `context/flows/models/send-back.md`, `context/flows/loops/index.md`, `context/flows/evals.md`, `context/index.md` (every row naming `server/agent/loop.py` names `server/agent/turn.py`, and `server/agent/core/*` where the loop logic is meant)

**Interfaces:**
- Consumes: `run_loop`, `Event`, `Step`, `Session`, `BLOCKED` from Task 2; `PendingWrite`, `Adapter` from Task 1.
- Produces, in `server/agent/turn.py`: `run_turn` with today's exact signature and return; `KaSession` implementing `Session`. Callers import `Event`, `BLOCKED` and `PendingWrite` from `server.agent.core`, `run_turn` from `server.agent.turn`. Tests that imported `wrap_untrusted` from the loop import it from `server.agent.context`.

`run_turn` keeps today's work before the loop: `turn_span`, `ctx.db`/`ctx.conversation_id`, the system prompt built once, `start`, saving the user message unless `message_saved`, the time stamp, then `run_loop(KaSession(...), adapter, approve=..., on_event=..., queue_risky=..., tainted=bool(attachments))`. `KaSession` holds `db`, `ctx`, `conv_id`, `start`, `stamp`, `hidden`, `trace_id`, `asked` (`getattr(adapter, "model", "")`), the per-turn `image_cache` and `now`:
- `step()`: visible tools minus hidden, `compact_history`, `expand(_with_now(...))`, `[system, *thinking_for(...)]`, `tool_specs(visible)`, and `earlier_untrusted` from `conversation_read_untrusted(...) or has_attachments(history[:start])` exactly as today.
- `save(m)`: `db.add_message(conv_id, m, now(), trace_id)` for assistant messages, without `trace_id` for tool messages, as today.
- `run_tool(name, args)`: today's `_run` minus the approval step: `ToolError` and other exceptions become `error: ...`; plain results are JSON and wrapped when the tool is untrusted; a `PendingWrite` comes back with `apply` replaced (`dataclasses.replace`) by one that returns `failed: <e>` on `ToolError` and wraps the text when the tool is untrusted.
- `traced`: `tool_span(name, args, private)` with today's `private` check. `blocked`: today's `add_activity` line. `tool_done`: `db.mark_private` when the tool is `private`.

- [ ] **Step 1: Point the callers and tests at the new imports first** (`server.agent.turn`, `server.agent.core`, `server.agent.context`). Run `uv run pytest -q`. Expected: FAIL, `No module named 'server.agent.turn'`.

- [ ] **Step 2: Add `Tool.memory` and set it on `remember`; write `server/agent/turn.py`; delete `server/agent/loop.py`.**

- [ ] **Step 3: Run** — `uv run pytest -q > <workspace>/suite.txt; tail -3 <workspace>/suite.txt` and `uv run ruff check .`. Expected: every test passes, ruff clean. `git diff main -- tests | grep '^[-+] *assert'` prints nothing (no assertion changed). `grep -rn 'agent.loop\b\|agent import loop' server tests context` prints nothing.

- [ ] **Step 4: Run the offline eval harness** — `uv run pytest tests/evals/test_harness.py -q`. Expected: PASS (it drives `run_turn` end to end on a copied repo with the fake adapter). The live evals (`-m live`) cost money and wait for the owner.

- [ ] **Step 5: Update the flow docs and index, commit**

```bash
git add -A server tests context
git commit -m "refactor(agent): Ka harness runs the core loop; server/agent/loop.py removed"
```
