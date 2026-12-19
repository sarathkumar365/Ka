# Agent core split: design

## Intent

`server/agent/loop.py` is the agent loop: call the model, run the tools it asks for, ask for
approval, repeat. Today it also reaches straight into Ka's database, attachments, toolkits,
tracing and prompt. The owner wants the loop itself separate from the system around it, so it
can later become a library of its own, and so later work (live thinking, compaction) changes
one side without touching the other.

## Goals

- A core package, `server/agent/core/`, that holds the loop and the types it speaks in, and
  imports nothing from Ka.
- A harness, `server/agent/turn.py`, that plugs Ka's database, prompt, toolkits, attachments
  and tracing into the core.
- No behaviour change. Every event, stored message, error string and trace stays the same.

## Non-goals

- A separate pip package, its own `pyproject.toml`, or publishing it.
- Streaming, async, compaction, or any new loop feature.
- Changing what any caller of `run_turn` passes or gets back.

## Bar (how we know it worked)

1. A test parses every file in `server/agent/core/` and fails if any imports `server.*`
   outside `server.agent.core`, or any third-party package. Stdlib only.
2. A core test runs a full turn (tool call, approval, answer) with an in-memory session: no
   `Db`, no `Config`, no files.
3. The whole existing suite passes with no assertion changed; only import paths move.

## Approaches

| | Approach | Trade-off |
|---|---|---|
| **A (picked)** | Core package inside the repo, behind a `Session` protocol the harness implements. A test enforces the import rule. | Lifting it out later is a folder move plus a `pyproject`. Costs one interface to keep small. |
| B | Keep one file; pass Db, tracing and prompt in as callables. | Smallest diff, but nothing stops the next change from importing `Db` again. The boundary isn't real. |
| C | A separate top-level package with its own `pyproject` now. | The real library, but packaging, versioning and two installs before anyone else uses it. |

## Where the line falls

**Core** (`server/agent/core/`, stdlib only):
- `types.py`: `Adapter`, `Reply`, `ToolCall`, `Usage`, `AdapterError`, `SOMETHING_WENT_WRONG`
  (moved from `adapters/base.py`, which is deleted), `PendingWrite` (moved from the tool
  registry), and `ToolInfo`, the labels the loop reads off a tool.
- `loop.py`: `Event`, `Step`, `Span`, `Session`, `run_loop`, `MAX_TOOL_CALLS`, `BLOCKED`,
  `REMEMBER_BLOCKED`. Holds the step limit, the bad-JSON handling, the approval seam, the
  headless queue and the untrusted-content guard.

**Harness** (`server/agent/turn.py`): `KaSession` and `run_turn`. Saves the user message, builds
the system prompt once, and per step: visible tools (loaded toolkits, minus hidden), compacted
history, files expanded, the time stamp, thinking kept for the model that made it, and the
JSON tool specs. Runs tools (validation, errors as text, untrusted wrapping), traces each tool
and the turn, logs blocked calls, marks private chats.

Adapters (`openai_compat`, `fallback`, `fake`) stay outside core: they read Ka's config and
the model catalogue. `tool_specs` moves to the tool registry, since it reads pydantic schemas.

## Decisions

- The guard's `remember` rule becomes a tool label: `Tool.memory = True` on `remember`, and the
  core refuses a memory tool while outside text from earlier turns is still in view. The
  message text stays the same.
- The harness wraps every `PendingWrite.apply` so it never raises: a `ToolError` becomes
  `failed: ...`, and an untrusted tool's result comes back wrapped. The core never sees a Ka
  exception type.
- Callers keep `run_turn`'s signature. They change one import, `server.agent.loop` to
  `server.agent.turn`.
- No re-exports left behind: every importer of a moved name imports it from its new home.

## Left to the builder

Internal helper names, the order of `Session` methods, and how the in-memory test session is
written.
