# Flow: chat (UI)

**Summary.** The browser posts a message to `POST /api/chat` and reads the reply as server-sent events. The agent loop (`run_turn` in `server/agent/turn.py` over the [core loop](../agent-core/index.md)) runs in a worker thread; a write needs a yes or no from the browser through `POST /api/approvals/{id}` before anything is saved.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as server/api/chat.py
    participant L as run_turn (thread)
    B->>A: POST /api/chat {conversation_id?, text, client_id, model?, effort?, edit_of?}
    A->>A: Db.start_turn: chat + model choice + user message + files + turns row, one transaction
    A->>L: start thread
    L-->>B: conversation, tool_call, tool_result
    L-->>B: approval {approval_id, summary, diff}
    B->>A: POST /api/approvals/{id} {approve}
    A->>L: broker.resolve
    L-->>B: answer, done
```

## Worked example

The person types "relabel account A-01". The model calls `profile_propose_change`; the loop emits an `approval` frame with the diff. The loop thread blocks in `ApprovalBroker.wait`. They tap Yes, the browser posts the answer, the thread resumes, `apply()` commits to the data repo, the model writes its answer, and the stream ends with `done`. Each tool result also writes one row to the activity log.

## The Ka entity and the composer

One element, the Ka entity, changes shape per phase: a blob on the empty home, the composer's border while typing, a ring while thinking, a sliding bar while a tool runs, a halo while waiting for a yes. The composer's placeholder carries the status. Everything is measured from one bottom value so it lines up on iPhones, and the thread follows new text only while the reader is at the end. Details: [entity.md](entity.md).

An empty chat shows one line, `HEADLINE` in `emptyState.ts` ("Hello world", 17 Dec), or the Set up card while onboarding is needed.

When `voice_ready` is true in `/api/settings` (an `OPENAI_API_KEY` or a local `voice.base_url` is set), the mic takes the send button's place in an empty box; a spoken message is transcribed first and then sent through this flow unchanged ([voice flow](../voice/index.md)).

The body may also carry `attachments: [id, ...]` (up to 4, uploaded first through `POST /api/attachments`), and `text` may be empty when it does. The ids are checked before a conversation is created, then bound to it; the stored user message keeps its text and gains `attachments: [{id, kind, name}]`, which the conversation view returns on the user item ([attachments](../attachments/index.md)).

The body may also name a `model` and an `effort` for the chat (the picker). They are checked against the offered models, saved with the turn claim, used by every later turn of the chat (the worker builds its adapter from the effective choice) and returned as `model` and `effort` by the conversation view; an unknown model or an effort the model does not list is a 422, and with the picker off they are ignored ([choice](../models/choice.md)). The page sets them from a chip above the composer, `GPT-6.1 Terra · Thinking: medium`, and sends them only when they differ from what the chat has stored; the chip is hidden in local modes and disabled while a turn runs ([picker](../models/picker.md)). Text over 8000 characters is a 422 with the copy `That message is too long (8,000 characters at most). Attach it as a file instead.`

Each stored assistant message also holds the answering `model` and its opaque `reasoning_details`; the conversation view and the stream never return them, and later model calls get them only for the same model ([send-back](../models/send-back.md)).

Each Ka reply carries a thumbs up or down that is saved and scored in Langfuse ([feedback](feedback.md)). A copy button sits first in the same row under every answer, even one without a message id; it uses `navigator.clipboard` and falls back to a hidden textarea with `execCommand('copy')` (`lib/clipboard.ts`; also when the clipboard API refuses; the textarea is not read-only because iOS Safari selects nothing in one, and focus returns where it was) because the app is sometimes opened over plain `http://` on the home network, where the clipboard API is missing. A failed copy shows the generic error.

Each sent message with an id (from the `conversation` frame's `message_id`, or `id` on history user items) shows a pencil under it while Ka is idle, unless it has no text (files only: edit changes text only). Tapping it puts the text in the composer and a strip above it, "Editing message" with a cancel. Sending then posts `edit_of` with that id; the page drops that row and everything after it (`edit` in `state.ts`) and the server supersedes the same rows ([ask-question](../ask-question.md)). An edit changes the text only: the row's own files go again by id, the paperclip is hidden, and files picked before the edit wait for the next message. Cancel or switching chats ends the edit and empties the box; an empty box cannot send, as usual.

After a send, the thinking ring sits in the thread under the owner's message (`pendingReply`), so the wait shows where the reply will land. While it shows, the composer keeps its resting ring instead of a second thinking ring (`entityMode(..., ringInThread)`; the owner asked for one spinner, at the top, 17 Dec). The ring in the thread is the only busy indicator: a running tool leaves the entity docked. It stays through tool lines and after an approval is decided, and goes when answer text or an error arrives or while an approval waits for a yes.

iPhone home-screen check (owner, not yet run). Log any failure in `context/issues/tracker.md`:
- [ ] The composer stays pinned with no lag while the keyboard opens and closes.
- [ ] No scroll bar shows.
- [ ] The thread follows the reply and stops following when scrolled up.
- [ ] The ring sits under the sent message and goes when the reply starts.

## Why this way

- **Loop unchanged.** The loop's `approve` callback is synchronous, so the web layer blocks a worker thread instead of changing the loop. Cost: one thread per running turn.
- **Answer arrives whole.** Adapters do not stream tokens. The UI types the answer out; reduced-motion users get it instantly.
- **Message saved first, in one transaction.** `Db.start_turn` (`begin immediate`) creates the chat if new, stores the picked model and effort, saves the user message with the browser's `client_id`, links its files and adds a `turns` row; any refusal rolls all of it back. The worker only adds the reply and deletes the row in `finally` (`end_turn`). Before 17 Dec (KA-049) these were separate steps: a refused file left an empty chat, a failure left files with no message, and the busy check lived in server memory, lost on restart. This is the pattern of idempotency keys (Stripe), client message ids (Slack, Matrix) and chat apps that store the message on arrival. A turn queue with workers was rejected: one process is the deployment, and it overlaps streaming (F-007).
- **No retry on stream errors yet.** `client_id` makes a resend safe (the server refuses a repeat), but no retry UI exists.

## Private chats

Every tool registered with `private=True` (finance tools and `import_statement`) marks the conversation private in `ka.db` (`private_conversations`) the moment it runs. Tools whose result only sometimes holds finance data mark it themselves through `ctx.mark_private()`: `profile_search` when a hit is in `accounts.yaml` or `rules/merchants.yaml`, `profile_search_conversations` when a snippet comes from a private chat, and `profile_propose_change` on accounts, merchant rules or type rules. Loading the finance toolkit, or reading its memory, marks the chat only when that memory has entries (`private_toolkit`: its tools are `private`), since that memory goes into the history. An attached file the finance parser recognises as a bank statement marks the chat private in the turn claim ([attachments](../attachments/index.md)). The model does not change: since 22 Nov (KA-014) every chat uses `models.chat`, and the separate private chain is gone. The marker still decides what leaves Ka: traces carry no content from a private chat (see [tracing](../tracing.md)), web search refuses personal details in its queries, and nightly extraction drops any item with a number from it.

- **Why per conversation, not per call.** Once amounts are in the history, every later call resends them, so the whole chat is treated as finance.
- **Why the private route went.** It doubled the model setup and failed whole chats when its one provider was down, while the chat model already runs on providers chosen per task. Per-category models replace it.

## Failure cases

| Case | Result |
|---|---|
| Third chat turn of one account while two are running | 429 "Another chat is still answering. Try again in a moment."; other accounts unaffected |
| Approval never answered (tab closed) | declined after `approval_timeout` (600 s) or when the stream closes; nothing written |
| Approval answered twice | second call gets 404; change applied once |
| Provider error (no credits, timeout) | `error` frame with the readable message; user message and its files stay saved |
| Second turn in a running conversation (another tab) | 409 "a turn is already running in this conversation"; nothing saved |
| Same `client_id` sent again | 409 "This message was already sent."; one turn ran |
| Server restarted mid-turn | `turns` rows cleared at start; the chat takes a new message |
| Freeing the chat fails at the end of a turn (database locked) | logged and tried once more on a fresh connection; the stream ends with `done` either way |
| Attachment id of another account or another chat | 404; the claim rolls back, no conversation is created |
| No text and no attachment | 422 |
| Text over 8000 characters | 422, first `msg` is the too-long copy; the thread shows it without the `Value error, ` prefix |
| Model not offered, or effort the model does not list | 422 `That model is not offered.` / `That model does not take this thinking level.`; nothing saved |
| Web search off | the system prompt says so; the model answers that web search is off instead of offering to look things up |
| Edit refused (the message was superseded in another tab, or belongs to another chat), or the stream fails before its `conversation` frame | the page reloads the chat's history (`openChat`, the same path as opening a chat) so it matches the database, then shows the error (404 `That message can't be edited.` through `errorText`) under it and puts the edited words back in the composer (`fill`) |
| Unexpected exception | `error` frame "Something went wrong. Try again."; details stay in the server log |
| `AdapterError` | `error` frame carries only its `user` copy (no credits, model not answering, no key, daily cap, cut off), else "Something went wrong. Try again."; the detail (type and field names) goes to the log and never to the browser or the activity log |
| Any failure before the stream opens (`errorText` in `ui/src/lib/api.ts`) | 4xx: the server's text; 5xx or anything unknown: "Something went wrong. Try again."; fetch itself failed (`NetworkError`, set in `send`): "Connection lost."; any other `TypeError` is generic; never a stack, raw JSON or a browser error message |

Source: `server/api/{chat,approvals,describe,conversations,models}.py`, `ui/src/features/chat/*`, `ui/src/app/Sidebar.tsx`, `ui/src/lib/stream.ts`, `ui/src/lib/clipboard.ts`

Interview questions: [chat.interview.md](../interview/chat.interview.md)
