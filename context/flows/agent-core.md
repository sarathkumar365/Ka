# Flow: agent core

**Summary.** The agent loop (ask the model, run the tools it asks for, ask the owner before a write, repeat) lives in `server/agent/core/` and imports nothing but the standard library. Everything Ka-specific (database, prompt, toolkits, attachments, tracing) reaches it through one small `Session` protocol, so the loop can be tested with a list in memory and lifted out as a library later. The core owns the rules that must not drift: the 10-call step limit, bad-JSON handling, the approval seam, the headless queue and the untrusted-content guard.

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
    G -->|otherwise| X[session.traced + session.run_tool]
    X -->|PendingWrite| AP[approve? apply : declined]
    U & Q & B & X & AP --> T[session.save tool message]
    T --> S
```

## Worked example

`tests/agent/core/test_core_loop.py` drives the loop with `MemorySession`: a list of saved messages, a dict of fake tools carrying the five `ToolInfo` labels (`name`, `risk`, `untrusted`, `approval`, `memory`), and a `traced` that records names. The adapter is `FakeAdapter`, a scripted list of `Reply` objects.

1. `run_loop(session, adapter, approve=...)` calls `session.step()`. The session decides what the model sees (system prompt first, history, visible tools and their JSON specs). The core never builds a prompt, because what goes into it (compaction, files, time stamps, thinking blocks) is Ka policy that changes often.
2. `adapter.complete(step.messages, step.specs)` returns two tool calls, `nope {}` and `lookup {"q": "x"}`. The core saves the assistant message in OpenAI's `tool_calls` shape, since that is the shape every stored chat already has.
3. The guard looks each call up in `step.tools` by name. `nope` is not there, so it gets `error: unknown tool: nope` fed back: the model asked for something not loaded or made up, and must learn so rather than reach it.
4. `lookup` is safe, so `_execute` parses the arguments (bad JSON becomes text for the model, not an exception), emits `tool_call`, and opens `session.traced`. Inside, `session.run_tool` returns a string; the span records it. `session.tool_done` then runs (Ka uses it to mark finance chats private).
5. The tool message is saved, the loop calls `step()` again, the model answers `done`, the core saves it and emits `answer` with the stored message id.

A write tool returns a `PendingWrite` instead of a string. The core emits `approval` with the summary and diff and asks `approve`; a no is fed back as `user declined; nothing was changed`. The session's `apply` never raises: the harness turns every failure into text before the core sees it, so the core needs no Ka exception type. An `approve` that raises also becomes `error: Type: message` tool text.

## Why this way

- **A protocol, not callables or a separate package.** Passing Db and tracing as loose callables left nothing stopping the next change from importing `Db` again; a separate package with its own `pyproject` costs packaging before anyone else uses it. A `Session` plus `tests/agent/core/test_boundary.py`, which fails on any non-stdlib import, makes the line real at low cost.
- **The memory rule is a label.** The old guard checked `c.name == "remember"`. Now any tool with `memory=True` is refused while outside text from earlier turns is still in view (`step.earlier_untrusted`), because a planted line in an old statement could still steer it.

## Failure cases

| Case | Result |
|---|---|
| Arguments not JSON, or not an object | `invalid JSON arguments` / `invalid JSON arguments: expected an object` fed back |
| Risky call after an untrusted read this turn, or beside one in the same reply | `BLOCKED`, `session.blocked(name)`; a call never taints itself |
| Memory tool while earlier outside text is in view | `REMEMBER_BLOCKED`, only when not already blocked |
| Headless run (`queue_risky` set) | every risky call becomes a card; an approval tool's diff is built first, and a failure building it comes back as text |
| More than 10 tool calls | `step limit reached; ...` per extra call, then a `stopped` answer naming the last step |
| Model returns neither text nor calls | `(no answer)` |
| Call to a tool not visible this step | `error: unknown tool: <name>`, and no `tool_done`. The old loop still marked the chat private when that tool was a hidden private one; nothing ran, so no finance data entered the history |

## The Ka harness

`server/agent/turn.py` plugs Ka in. `run_turn` (same signature as before) opens `turn_span`, builds the system prompt once, saves the user message unless the web chat already did, stamps the owner's local time, then calls `run_loop` with a `KaSession` (`tainted` when the turn brings attachments). `KaSession.step` recomputes the visible tools every call (`load_toolkit` adds some mid-turn, a loop run hides some), compacts history, expands attachments, adds the time stamp and the thinking blocks for the asked model. `run_tool` turns Ka's `ToolError` and any other exception into `error: ...` text, JSON-dumps plain results and wraps untrusted ones in `<untrusted>`; a `PendingWrite` comes back with an `apply` that maps `ToolError` to `failed: ...` and wraps too. `save` stores assistant messages with the trace id, tool messages without. `traced` is `tool_span`, `blocked` writes the activity line, `tool_done` marks the chat private after a `private` tool. Only `remember` carries `memory=True`.

Interview questions: [interview/agent-core.interview.md](interview/agent-core.interview.md).
