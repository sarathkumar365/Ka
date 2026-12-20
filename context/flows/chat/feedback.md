# Flow: chat feedback

**Summary.** Each Ka reply can be rated thumbs up or down with an optional note. The rating is saved in `ka.db` first, then sent to Langfuse as a boolean score on the trace of the turn that produced the reply. A thumbs down is the signal to filter bad chats in Langfuse and turn them into eval cases by hand.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as server/api/feedback.py
    participant D as ka.db
    participant L as Langfuse
    B->>F: POST /api/feedback {message_id, rating, note?}
    F->>D: upsert feedback row, read messages.trace_id
    F-->>B: {"saved": true}
    F-)L: background: POST /api/public/scores
```

## Worked example

A turn runs inside `turn_span`, which now yields the 32-hex trace id (None when tracing is off). `KaSession.save` stores it on every assistant row, the final one included (`messages.trace_id`) and puts the row id in the `answer` frame as `message_id`, so the UI knows what to rate. `GET /api/conversations/{id}` returns `id` and `feedback` (`{rating, note}` or null) on each assistant item, so ratings survive a reload. A tap posts to `/api/feedback`; `Db.set_feedback` upserts one row per `(user_id, message_id)`, so changing a rating or adding a note after a thumbs down overwrites. The score is sent in a FastAPI background task: `send_score` posts `{id: "<trace>-user-feedback", traceId, name: "user-feedback", value: 1|0, dataType: "BOOLEAN", comment}` with basic auth and a 3 s timeout. `comment` is the note, left out for a private chat. The fixed id makes Langfuse overwrite the earlier score instead of adding another.

## UI

`ui/src/features/chat/Feedback.tsx` renders under every reply. It shows only under the last assistant text of a turn (the answer): earlier text before a tool call also has a message id but is not what the owner rates. Ids come from the `answer` frame live and from `items[].id` on reload; `items[].feedback` seeds the selected thumb and note. The thumb shows selected at once and reverts if the save fails. The buttons are small core `IconButton`s (`thumbsUp`, `thumbsDown`, `note`, 28px) with `aria-label`s and `aria-pressed`, in the `ReplyActions` row after the copy button on every screen width. The note box stays closed until the note icon ("Add a note", "Edit note" once sent) is tapped, and exists only after a thumbs down; it opens under the row as the FeedbackNote: a `Card` form with a `Field` ("What went wrong?") and `Textarea`, Cancel, and "Send note", which shows the busy Ring and "Sending" while it saves (loading rule L2).

## Why this way

- **Save first, send later.** Langfuse is self-hosted and may be down; a failed send returns False and is dropped, the rating stays in SQLite.
- **Score on the trace, not the message.** Langfuse filters and reviews by trace, and a chat turn is one trace.
- **Private chats send the rating only.** The note stays in SQLite, since it may quote finance data.
- **Send what is saved now.** The background task re-reads the row, so taps finishing out of order cannot leave Langfuse behind the database.

## Failure cases

| Case | Result |
|---|---|
| Flag off | 404, as if the route did not exist |
| Message missing, not Ka's, or another account's | 404 |
| Tracing off when the reply was made | no trace id; rating saved, nothing sent |
| Langfuse down or keys missing | rating saved, send dropped silently |
| Note over 500 characters | 422 |

Source: `server/api/feedback.py`, `server/tracing.py` (`turn_span`, `send_score`), `server/store/db.py`, `server/agent/turn.py`, `ui/src/features/chat/Feedback.tsx`, `ui/src/core/Icon.tsx`
