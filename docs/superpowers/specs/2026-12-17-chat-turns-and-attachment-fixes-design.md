# Chat turns saved first, attachment fixes and the dictation wave

Date: 2026-12-17. Status: approved in conversation (approach B; wave look confirmed).

## Why

The first real use of attachments (F-001, F-002) on an iPhone and a desktop turned up eight problems.
The worst one is in the core of a chat turn. `POST /api/chat` does its steps one after another,
with no single transaction around them: check the files, create the chat, link the files, then
save the message in a worker thread. A failure part way leaves an empty chat or files linked to a
chat with no message (reproduced 17 Dec). A double send makes two turns. The lock that allows one
turn per chat lives in server memory, so a restart forgets it. The owner wants this fixed at the
core, the way chat products do it, and not patched.

The owner also wants a live wave while dictating, so they can see the mic is hearing them: tall
bars while speaking, flat while pausing.

## Goals

1. A turn's claim is all or nothing: chat created if new, user message saved, files linked to that
   message, turn marked as running, in one database transaction. A failure leaves nothing behind.
2. The user message is saved before the model runs. A model failure keeps the message and its
   files in history.
3. A repeated send with the same browser-made message id is refused, not run twice.
4. Running turns are recorded in the database; the server clears them on start.
5. Photos are decoded in the sandbox (`server/sandbox.py`), not in the server process.
6. Normal image formats are accepted: JPEG, MPO, PNG, WebP, GIF (first frame), BMP, TIFF, AVIF,
   HEIC/HEIF.
7. A dictated message waits for uploads still running; if one failed, the words go into the box.
8. With flag `attachments` off, old chats show file names instead of broken images.
9. Each image is read from disk once per turn, not once per model call.
10. Documents sent whole share one budget per model call.
11. A live wave while dictating (flag `voice_wave`, default off).
12. Land the fixes already made on 17 Dec: paste, drag and drop, eager thumbnails, one thinking ring.

## Non-goals

- A turn queue or job table with workers (approach C). Turns stay a thread per request.
- Several server processes. One process stays the deployment; the database lease only makes the
  state survive restarts and keeps the door open.
- Automatic resend on a lost connection. The message id makes it safe later; no retry UI now.
- Editing or regenerating messages (F-003), streaming tokens (F-007).

## Approaches considered (owner picked B)

- **A. Small patch:** wrap "create chat + link files" in one transaction. Leaves the double send,
  files with no message and the restart gap. Rejected.
- **B. Save the message first (picked):** one transaction at send claims the turn and saves the
  message; the worker only adds the reply. Same pattern as idempotency keys (Stripe
  `Idempotency-Key`), client message ids (Slack `client_msg_id`, Matrix transaction ids) and chat
  apps that save the user message on arrival. Lays groundwork for F-003 (message ids on files) and
  F-007 (a reconnect can find the turn).
- **C. Turn queue:** turns as jobs with a worker pool and subscriptions. Survives several
  processes but is large and overlaps F-007. Rejected for now.

## Design

### The turn claim (server)

- Migration `_m7_turns`: `messages.client_id` (text, null) with a unique index on
  `(user_id, client_id)` where not null; `attachments.message_id` (integer, null); table
  `turns (conversation_id text primary key, user_id text not null, started_at text not null)`.
- `Db.start_turn(...)` runs in one `begin immediate` transaction. In order: refuse if the
  conversation has a turn row (`TurnBusy`), refuse if the account has `max_turns` rows
  (`TooManyTurns`), refuse a known `client_id` (`DuplicateMessage`), create the conversation if
  none was given, insert the user message (and its search row), link each file with the existing
  conditional update (now also setting `message_id`), insert the turn row, mark the chat private
  when a file is a recognised statement. Any refusal rolls everything back.
- `Db.end_turn(conv_id)` deletes the row; the worker calls it in `finally`. On start the server
  deletes every row (`clear_turns`), next to `fail_interrupted_intake_jobs`.
- `run_turn` gains `message_saved: bool = False`. When true it does not insert the user message;
  the terminal chat (`server/chat.py`) and loops (`server/loops/agent_task.py`) keep the old path.
- `app.state.running`, `app.state.lock` and `app.state.turns_by_user` go away. `MAX_TURNS = 2`
  stays in `server/api/chat.py` and is passed to `start_turn`.
- HTTP answers keep today's texts: 409 "a turn is already running in this conversation",
  429 "Another chat is still answering. Try again in a moment.", 404 "no such attachment";
  new: 409 "This message was already sent." for a repeated `client_id`.

### The browser

- Each send carries `client_id`: 32 hex characters from `crypto.getRandomValues` (works over
  plain http, where `crypto.randomUUID` does not).

### Images

- `save_upload` runs the image check through `run_limited`, as PDFs and tables already do
  (measured: 0.15 s inline, 0.31 s sandboxed for 12 MP).
- Accepted: JPEG, MPO, PNG, WEBP, GIF, BMP, TIFF, AVIF (Pillow 13 reads all of these), HEIF
  through `pillow-heif` (new dependency, BSD-3; registered with `register_heif_opener()`).
  Multi-frame files keep the first frame. Saved as PNG when the image has transparency, JPEG
  otherwise. The picker's `ACCEPT` adds `.heic,.heif`.

### Model copy

- `expand` takes a per-turn cache of image parts keyed by stored path; `run_turn` creates it once.
- `INLINE_BUDGET = 40_000` characters per model call. Walking files from newest to oldest, a
  document of `INLINE_CHARS` (12,000) or less goes whole while it fits the budget; the rest go as
  outline plus `files_read`/`files_search`, as large files do today.

### Composer

- Dictation: when the transcript arrives while uploads run, it waits and sends when they finish.
  If any upload failed, the words go into the box and a notice says
  "A file didn't upload. Your words are in the box."
- `SentAttachments` with the flag off shows each file by name, without image or link.

### The dictation wave (flag `voice_wave`, default off)

```
speaking:  ● 0:07  ▁▂▅▇▆▃▂▅▇█▆▃▁▂▄▆▅▂
pause:     ● 0:09  ▆▃▁▂▄▆▅▂·············
```

- The recorder reads the level from the recorded stream through a Web Audio `AnalyserNode`: no
  second mic prompt, nothing sent changes. The `AudioContext` is made inside the tap, since iOS
  keeps one made later silent.
- Every 50 ms the level becomes one bar; bars scroll right to left after the timer in the box.
  Under a floor of 0.02 RMS the bar is a dot. Drawn on a canvas with `requestAnimationFrame`, no
  React render per bar.
- While the clip uploads the bars freeze; they clear when the box is free. The bright listening
  ring stays.

## Constraints (repo rules)

- New in-progress features go behind a flag, default off (`voice_wave`). The turn claim is a core
  change to how chat works and is not flagged.
- Flow docs change in the same commit as the code (`flow-docs` skill): chat, ask-question,
  attachments, voice, and `context/index.md` where rows change.
- Every issue goes in `context/issues/tracker.md` (KA-046 onward); fixed ones get the commit hash.
- Tests: one per risky behaviour.
- No personal data in tests or fixtures.

## Success bar

- A forced failure between claim and reply leaves the user message with its files in
  `GET /api/conversations/{id}`; a refused claim leaves zero new conversations and zero messages.
- Two posts with one `client_id` give one turn and one 409.
- After a server restart, a chat whose turn was cut off accepts a new message.
- Photos in each listed format upload and show in a reopened chat; on the owner's iPhone a portrait
  photo uploads.
- On the iPhone, the wave rises while speaking and is flat during a pause.

## Left to the builder

Exact bar width and colours (theme tokens), the analyser's `fftSize`, how the turns table is
cleared on start (one statement is enough).
