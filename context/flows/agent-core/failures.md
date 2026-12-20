# Agent core: failure cases

| Case | Result |
|---|---|
| Arguments not JSON, or not an object | `invalid JSON arguments` / `invalid JSON arguments: expected an object` fed back; in a headless run nothing is queued |
| Risky call after an untrusted read this turn, or beside one in the same reply | `BLOCKED`, `session.blocked(name)`; a call never taints itself |
| Memory tool while earlier outside text is in view | the caller's `memory_blocked` text (Ka: `REMEMBER_BLOCKED` in `turn.py`, pointing at `propose_memory`), only when not already blocked |
| Headless run (`queue_risky` set) | every risky call becomes a card; an approval tool's diff is built first, and a failure building it comes back as text |
| More than 8 calls in one reply | calls 9 on get `skipped: at most 8 tool calls per step; ask again for the rest` (on the 8th step: the budget text below), with no `tool_result` event and no part in the untrusted-read check; the turn goes on |
| 8 tool steps used | the loop does not ask the model again with tools: right after the 8th step's results it makes one call with the same specs, `tool_choice="none"` and `FINAL_NOTE` as a last user message (not saved); its text is the `answer`. Empty, still asking for tools, or an `AdapterError`: `stopped` with `Stopped after 8 tool steps without an answer. Last step: <name> <args>` |
| Model returns neither text nor calls | `(no answer)` |
| The `approval` event sink or `approve` raises | `error: Type: message` as the tool result; the turn goes on |
| Call to a tool not visible this step | `error: unknown tool: <name>`, and no `tool_done`. The old loop still marked the chat private when that tool was a hidden private one; nothing ran, so no finance data entered the history |
| The adapter raises `AdapterError` | it propagates to the caller; messages saved so far stay saved |
| Streaming, the adapter raises after text went out | the text shown is saved as the assistant message with `REPLY_STOPPED` appended, then the error propagates. In the final no-tools call it propagates too, never followed by the canned `stopped` text |

Back to [agent core](index.md).
