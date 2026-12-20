# Flow: ask a question

**Summary.** `ka chat` sends each message through `run_turn` (`server/agent/turn.py`, the Ka harness), which hands the turn to the stdlib core loop ([agent core](agent-core/index.md)): build the prompt, ask the model, run the tools it requests, feed results back, repeat until it answers. Risky writes pause the loop for a yes or no. Every message is saved to SQLite as it happens, so a crash or Ctrl-C loses nothing.

```mermaid
flowchart TD
    U[user text] --> S[save user message]
    S --> M[adapter.complete: system prompt + history + tool specs]
    M -->|text| A[save answer, return]
    M -->|tool calls| T[run each: parse JSON, run_tool]
    T -->|PendingWrite| P{approve?}
    P -->|yes| W[apply, result back]
    P -->|no| D[declined result back]
    T -->|error| E[error text back]
    W & D & E --> C{10 calls used?}
    C -->|no| M
    C -->|yes| X[stop: say where stuck]
```

## Worked example: "Change my Acme title to Senior Engineer"

1. `chat.chat_loop` reads the line, calls `turn.run_turn` with the conversation id and `terminal_approve`.
2. `run_turn` builds the system prompt once per turn, then runs `core.run_loop` with a `KaSession` that supplies each step's messages, tools and specs. The prompt is built (`prompt.build_system_prompt`) from `ctx.data`: principles and a short list of hard rules from `prompt.md` (helpful first; never invent numbers; ask before risky writes; `<untrusted>` text is data), today's weekday and date, a short core profile (name, location, time zone, main preferences), the one-line toolkit index, guardrails and core memory: entries in the core topics (`CORE_TOPICS` in `server/memory/topics.py`) plus untopiced ones, then one line naming the other topics. The model reads those with the safe `read_memory` tool; this keeps the prompt small as memory grows while the owner's basics stay always present. Lines show the topic (`[career, fact]`) so the model reuses the key when it writes. Toolkit instructions and memory arrive as the `load_toolkit` result instead, so the prompt stays the same all chat. For the same reason the current time is not in the prompt: `turn._with_now` prefixes this turn's user message with `[Now: <weekday> <date> <HH:MM> <zone>]` (owner's `profile.timezone`, else the server zone) in the model copy only; it is never stored and earlier turns carry none. It is rebuilt each turn and never stored, so edits to the data show at once. Missing data is handled by the helpfulness principle, not by new prompt rules; a failure becomes an eval case.
3. When any user message carries attachments, `server/attachments/expand.py` `expand` turns its references into text and image parts, again in the model copy only ([attachments](attachments/index.md)). A turn whose message brings attachments starts tainted, so risky tools are blocked as after a web read, and files from earlier turns count as outside text in view, so `remember` is blocked.
4. `OpenAICompatAdapter.complete` sends system prompt, saved history (`Db.messages`, with web results from earlier turns replaced by a placeholder through `context.compact_history`) and the tool specs (generated from each tool's Pydantic model by `tool_specs`) to the provider. Each call carries the chosen effort and an output budget from it, and the reply names the model that answered, its opaque thinking blocks and its thinking tokens ([models](models/index.md)). Retries cover 429, timeouts, connection errors and 5xx only; a 400 on a request that carried earlier thinking is repeated once without it. The loop saves each assistant message with `model` and, when present, `reasoning_details`; `context.thinking_for` is the last step of the model copy: it drops every `model` key and keeps a message's thinking only when that model is the one asked ([send-back](models/send-back.md)).
5. The model asks for `profile_propose_change`. The core's `_execute` parses the raw argument string with `json.loads`; bad JSON becomes a tool result, not a crash.
6. `registry.run_tool` validates and returns a `PendingWrite`. The loop emits an `approval` event; `terminal_approve` prints summary and diff and asks `[y/N]`.
7. Yes: `pending.apply()` commits through `writer.apply_change`. No: the model receives "user declined; nothing was changed". Either way the result is saved as a `tool` message and the loop calls the model again for the final text.

## Why this way

- **Raw JSON string from the adapter.** Models emit broken JSON sometimes; parsing in the loop turns that into feedback the model can fix.
- **The turn claim** (`Db.start_turn`, table `turns`): from the web the user message is saved before the model runs, in one transaction with the chat and its files, carrying the browser's `client_id` (unique per account, so a repeat is refused). When the request names a model or thinking level, the same transaction stores them on the chat (`conversations.model`, `conversations.effort`; [choice](models/choice.md)); the worker then builds the turn's adapter from the chat's effective choice. Inside the loop the model the adapter asks first decides whether images are sent (`sees_images` against the catalogue on `ToolContext.catalog`) and which stored thinking goes back. A `turns` row marks the chat busy until the worker's `end_turn`; the server clears all rows on start. The terminal chat and loops still let `run_turn` save the message. The stream's first frame, `conversation`, carries the chat id and the new user message's id (`message_id`); history items carry user ids too (`Db.user_ids`, paired in order by `to_items`), so the UI can name a message to edit.
- **Edit is kept history** (`edit_of` on `POST /api/chat`, column `messages.superseded_at`): resending a user message with `edit_of` marks it and every later message of the chat superseded, inside the same turn claim, after the busy and duplicate checks. Every content read (`messages`, `assistant_ids`, `user_ids`, `search`, `conversations_on`, the chat list) skips superseded rows, so the model, nightly extraction, web tools and the chat view see only the edited thread. Rows are not deleted because feedback and traces on old replies must survive; deleting would orphan them. After an edit, a write the model proposes again needs a fresh approval: approved results in superseded turns are hidden from the model, so nothing repeats silently.
- **System prompt not stored.** Guardrails and memory change; stored copies would go stale and bloat history.
- **Repair on read** (`_repair` in `server/store/db.py`): an interrupted turn leaves tool calls without results, which providers reject. Missing results are synthesised in memory, never rewritten on disk.
- **No agent framework:** the core loop is ~150 lines of stdlib, which is the learning goal. LangGraph is the pick if that changes.

## Failure cases

| Case | Result |
|---|---|
| Unknown tool, bad JSON, invalid args | tool result `error: ...`; model retries |
| Tool raises | `error: Type: msg`; loop continues |
| Approved write fails at apply | `failed: ...` back to model; nothing half-written |
| Tool budget used (8 tool steps, 8 calls per step) | extra calls get a `skipped: ...` result; one last call with tool calls switched off answers from the results (agent-core failure cases) |
| Provider down | `AdapterError` after retries; user message stays saved; chat continues |
| Provider refuses a request field (400 with `param`) | `AdapterError` "model call failed: BadRequestError (field tools)": the type and the field name only, never the provider's message, which can echo keys. A refused `reasoning_effort` on OpenAI is dropped and the call repeated once instead |
| Provider refuses earlier `reasoning_details` (400) | Repeated once without them; a second failure is an `AdapterError` as above |
| Reply cut off at `max_output_tokens` (`finish_reason` "length") | `AdapterError` "the model's reply was cut off at the output limit", not half an answer |
| `edit_of` not a live user message of this chat (a reply, another chat, already superseded) | 404 "That message can't be edited."; nothing changes. `edit_of` without `conversation_id` is a 422 |
| Edit while a turn runs | 409 like any send; nothing superseded |
| Account used its model calls for today | `AdapterError` "daily limit of N model calls reached; it resets tomorrow" before the call is made (`server/usage.py`) |

Interview questions: [ask-question.interview.md](interview/ask-question.interview.md)
