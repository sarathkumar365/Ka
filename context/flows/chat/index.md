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

One element, the Ka entity, changes shape per phase: a blob on the empty home, the composer's border while typing, a resting ring in the box (dimmed and still while Ka works), a halo while waiting for a yes. The composer is not a status line: while Ka works it says "Reply or ask something else", disabled. Everything is measured from one bottom value so it lines up on iPhones; the whole pane scrolls the thread, which follows new text only while the reader is at the end. Details: [entity.md](entity.md).

An empty chat shows one line, `HEADLINE` in `emptyState.ts` ("Hello world", 17 Dec), or the Set up card while onboarding is needed.

After a send, one collapsible activity row under the owner's message holds the turn's steps and the only loading ring; code blocks have a copy button, and chat text comes from `ui/src/lib/strings.ts`. Details: [activity.md](activity.md).

iPhone home-screen check (owner, not yet run). Log any failure in `context/issues/tracker.md`:
- [ ] The composer stays pinned with no lag while the keyboard opens and closes.
- [ ] No scroll bar shows.
- [ ] The thread follows the reply and stops following when scrolled up.
- [ ] The ring sits in the activity row under the sent message, stays while steps run, and goes when the turn ends.

The request body's other fields and how the page uses them (voice, attachments, the model chip, stored reasoning, the copy button, editing a sent message): [send-options.md](send-options.md).

## Why this way

- **Loop unchanged.** The loop's `approve` callback is synchronous, so the web layer blocks a worker thread instead of changing the loop. Cost: one thread per running turn.
- **Answer streams (flag `streaming`).** The turn runs with `stream=True`, so text leaves the loop as `delta` events ([agent core: streaming](../agent-core/streaming.md)). `work` joins them and sends a `delta` frame at most every 50 ms (`DELTA_EVERY`); any other event first flushes it. Flag off: one `answer` event.
- **Message saved first, in one transaction.** `Db.start_turn` (`begin immediate`) creates the chat if new, stores the picked model and effort, saves the user message with the browser's `client_id`, links its files and adds a `turns` row; any refusal rolls all of it back. The worker only adds the reply and deletes the row in `finally` (`end_turn`). Before 17 Dec (KA-049) these were separate steps: a refused file left an empty chat, a failure left files with no message, and the busy check lived in server memory, lost on restart. This is the pattern of idempotency keys (Stripe), client message ids (Slack, Matrix) and chat apps that store the message on arrival. A turn queue with workers was rejected: one process is the deployment, and it overlaps streaming (F-007).
- **No retry on stream errors yet.** `client_id` makes a resend safe (the server refuses a repeat), but no retry UI exists.


## More

- [Streaming reply](streaming.md): one arriving item, words paced, blocks rendered once, half-written Markdown held back.
- [Private chats](private.md): which tools mark a chat private and what that stops from leaving Ka.
- [Failure cases](failures.md): every refusal and error with what the person sees.

Source: `server/api/{chat,approvals,describe,conversations,models}.py`, `ui/src/features/chat/*`, `ui/src/app/Sidebar.tsx`, `ui/src/lib/stream.ts`, `ui/src/lib/clipboard.ts`

Interview questions: [chat.interview.md](../interview/chat.interview.md)
