# Flow: agent core

**Summary.** The agent loop (ask the model, run the tools it asks for, ask the owner before a write, repeat) lives in `server/agent/core/` and imports nothing but the standard library. Everything Ka-specific (database, prompt, toolkits, attachments, tracing, even the wording that names Ka's tools) reaches it through one small `Session` protocol and a few `run_loop` arguments, so the loop can be tested with a list in memory and lifted out as a library later. The core owns the rules that must not drift: the step budget (8 tool steps per question, 8 calls per step, then one last call with tool calls switched off so the model answers from what it found), bad-JSON handling, the approval seam, the headless queue and the untrusted-content guard.

```mermaid
flowchart TD
    R[run_loop] --> S[session.step: messages, tools, specs, earlier_untrusted]
    S --> M[adapter.complete]
    M --> SV[session.save assistant message]
    SV -->|no tool calls| A[answer event, return text]
    SV -->|tool calls| G{guard per call}
    G -->|unknown name| U[error: unknown tool]
    G -->|risky + headless| Q[queue_risky card]
    G -->|risky + tainted| B[BLOCKED, session.blocked]
    G -->|memory tool + earlier outside text| MB[memory_blocked, session.blocked]
    G -->|otherwise| X[session.traced + session.run_tool]
    X -->|PendingWrite| AP[approve? apply : declined]
    U & Q & B & MB & X & AP --> T[session.save tool message]
    T -->|steps left| S
    T -->|8th step done| F[one call with tool_choice none + FINAL_NOTE]
    F --> A
```

## The pieces

- **`core/types.py`**: what the loop speaks in. `Adapter` (one method, `complete(messages, specs, tool_choice=None, on_text=None) -> Reply`; `"none"` sends the specs but forbids calls; `on_text` streams), `Reply`, `ToolCall`, `Usage`, `AdapterError`, `PendingWrite`, and `ToolInfo`, the five labels the guard reads off a tool (`name`, `risk`, `untrusted`, `approval`, `memory`).
- **`core/loop.py`**: `run_loop(session, adapter, *, approve, on_event, queue_risky, tainted, memory_blocked, stream)`, `Session`, `Step`, `Event`, `MAX_STEPS`, `MAX_CALLS_PER_STEP`, `FINAL_NOTE`, `BLOCKED`, `MEMORY_BLOCKED` (the generic refusal; Ka passes its own), `REPLY_STOPPED`.
- **[Streaming](streaming.md)**: `stream` sends answer text as `delta` events; tool steps end with `draft_end`; a half reply is saved with a note.
- **[Worked example](worked-example.md)**: one turn through `MemorySession`, the in-memory session the core tests use, from the first `step()` to the `answer` event.
- **[Ka harness](harness.md)**: `server/agent/turn.py`, where `run_turn` and `KaSession` plug Ka's database, prompt, toolkits, attachments and tracing in.
- **[Failure cases](failures.md)**: what the model gets back for bad JSON, unknown tools, blocked calls, the step budget, and calls that raise.

## Why this way

- **A protocol, not callables or a separate package.** Passing Db and tracing as loose callables left nothing stopping the next change from importing `Db` again; a separate package with its own `pyproject` costs packaging before anyone else uses it. A `Session` plus `tests/agent/core/test_boundary.py`, which fails on any non-stdlib import and on any Ka tool name in core source, makes the line real at low cost.
- **Budget steps, then answer.** A cap on single calls let one wide parallel reply spend the whole budget, and the turn ended with a canned stop while the results sat unread (KA-066). Counting model replies keeps parallel searches cheap; the final call with `tool_choice="none"` and a user-role note that is sent but never saved is the usual "final answer step". It follows the 8th step's results directly: asking once more with tools on would only spend a model call on calls that get skipped. The specs still go out because Anthropic refuses tool blocks in the history without tools defined; the note is a user message because a trailing system message gets a cache breakpoint and some providers hoist it. Only an empty final reply, one that still asks for tools, or an `AdapterError` gets the canned `stopped` text. Skipped calls get a tool message (the history stays valid) but no `tool_result` event, so chat never logs a call that did not run.
- **The memory rule is a label.** The old guard checked `c.name == "remember"`. Now any tool with `memory=True` is refused while outside text from earlier turns is still in view (`step.earlier_untrusted`), because a planted line in an old statement could still steer it. The refusal text is an argument, since the way out (Ka: `propose_memory`, which queues a card) belongs to the system around the loop.

Interview questions: [interview/agent-core.interview.md](../interview/agent-core.interview.md).
