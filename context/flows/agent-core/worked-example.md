# Agent core: worked example

`tests/agent/core/test_core_loop.py` drives the loop with `MemorySession`: a list of saved messages, a dict of fake tools carrying the five `ToolInfo` labels, and a `traced` that records names. The adapter is a scripted list of `Reply` objects defined in the test file itself, so the core tests import nothing from Ka's adapters.

1. `run_loop(session, adapter, approve=...)` calls `session.step()`. The session decides what the model sees (system prompt first, history, visible tools and their JSON specs). The core never builds a prompt, because what goes into it (compaction, files, time stamps, thinking blocks) is policy of the system around it and changes often.
2. `adapter.complete(step.messages, step.specs)` returns two tool calls, `nope {}` and `lookup {"q": "x"}`. The core saves the assistant message in OpenAI's `tool_calls` shape, since that is the shape every stored chat already has.
3. The guard looks each call up in `step.tools` by name. `nope` is not there, so it gets `error: unknown tool: nope` fed back: the model asked for something not loaded or made up, and must learn so rather than reach it.
4. `lookup` is safe, so `_execute` parses the arguments (bad JSON becomes text for the model, not an exception), emits `tool_call`, and opens `session.traced`. Inside, `session.run_tool` returns a string; the span records it. `session.tool_done` then runs (Ka uses it to mark finance chats private).
5. The tool message is saved, the loop calls `step()` again, the model answers `done`, the core saves it and emits `answer` with the stored message id.

A write tool returns a `PendingWrite` instead of a string. The core emits `approval` with the summary and diff and asks `approve`; a no is fed back as `user declined; nothing was changed`. The session's `apply` never raises: the harness turns every failure into text before the core sees it, so the core needs no exception type of its own callers. An `approval` event sink or an `approve` that raises also becomes `error: Type: message` tool text.

Back to [agent core](index.md).
