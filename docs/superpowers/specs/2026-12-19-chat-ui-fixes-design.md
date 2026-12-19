# Chat UI fixes (layer 2)

Date: 2026-12-19. Layer 2 of 3 (layer 1: `2026-12-18-model-picker-and-reasoning-design.md`;
layer 3: splitting the agent loop from the code around it). Covers F-003 copy and edit, the
feedback buttons, the double busy indicator, and turning a long paste into an attachment.

## Why

The owner uses Ka daily on an iPhone (installed web app) and on a computer. Today:

- Feedback under a reply shows the plain words "Up Down Add a note" on both: the component has
  no icons and no styles.
- While Ka works, two busy indicators show: the ring under the sent message, and the entity at
  the bottom (its sweep while searching, or its own ring when the thread has no ring).
- A reply can't be copied with one tap, and a sent message can't be fixed and sent again.
- A paste over 8,000 characters is refused with "attach it as a file instead"; the owner has to
  save it to a file first.

## Goals

1. One icon library for the whole UI, the same icons on phone and web.
2. Feedback: small thumb icons under each reply; the note box opens only after thumbs down.
3. One busy indicator: the ring in the thread, under the last item, for the whole turn
   (thinking, searching, tool steps). The bottom entity stays docked while Ka works.
4. Copy: an icon under each Ka reply copies its text (markdown source) to the clipboard, with a
   short "Copied" confirmation.
5. Edit and resend: an icon on each of your sent messages puts its text back in the composer in
   edit mode; sending replaces that message and everything after it with a new turn.
6. Long paste: pasted text over 8,000 characters becomes a `.txt` attachment named
   `Pasted text.txt` instead of filling the box.

## Non-goals

- Regenerate and search past chats (rest of F-003): later.
- Live thinking (F-008): parked.
- Undoing what an approved change already did. Edit never reverses an approved write.
- Editing a message while Ka is still answering it.

## Decisions

- **Icon library: `lucide-react` (ISC licence).** Same thin-line look as the current hand-drawn
  icons, imported one by one so the bundle only gets the icons used. Rejected: Heroicons (fewer
  icons, two weights to keep in step), `react-icons` (bundles many sets, mixed styles). Root fix,
  not a side path: the hand-drawn paths in `ui/src/lib/icons.tsx` are deleted and the file becomes
  the one map from Ka's icon names to Lucide components, behind the same `<Icon name=...>` call, so
  the app has one icon system. The phone app is the same React build, so phone and web match.
- **Busy indicator.** `pendingReply` decides the ring for the whole turn: shown while the phase is
  `thinking` or `searching` and no Ka reply or open approval has arrived. `entityMode` returns
  `docked` whenever the ring is in the thread, for both phases. The entity's own ring and sweep
  stay only for the case with no sent message (onboarding home), so nothing draws two indicators.
- **Edit is kept history, not deleted.** `messages` gets a `superseded_at` column. Sending with
  `edit_of: <message id>` marks that message and every later message in the chat as superseded,
  in the same transaction as `Db.start_turn` saves the new one. `Db.messages` skips superseded
  rows, so the model, memory extraction, web tools and the chat view all see the edited thread.
  Feedback and traces on old replies stay in the database.
- **Message ids for user messages.** History items and the live stream carry the database id of
  each user message, so the UI can name the message to edit. Messages saved before this change
  get theirs from history.
- **Edit keeps attachments.** Edit changes the text only; the edited message's attachments go
  with it unchanged (the UI sends their ids again). Removing a file means sending a new message.
- **Long paste.** Done in the composer's paste handler: over 8,000 characters, the text becomes a
  `File` and goes through the existing upload path (`files.pick`). The server's 8,000-character
  limit stays as the guard.
- **Copy.** `navigator.clipboard.writeText`; when it isn't there (old iOS, no HTTPS), a hidden
  textarea and `document.execCommand('copy')`. Failure shows the generic error copy.
- No feature flag: these are fixes to stable chat, and the owner asked for no flags on standard
  features.

## Docs

`context/flows/chat/index.md` (copy, edit), `context/flows/chat/entity.md` (one busy
indicator), `context/flows/chat/feedback.md` (icons), `context/flows/ask-question.md` (the
message store, `start_turn` and superseded rows), `context/flows/attachments/upload.md` (long
paste). Tracker: KA-054 follow-up (paste); F-003 status in `context/features.md`.

## Done means

- On the iPhone and in a desktop browser: thumbs show as icons; one ring while Ka works; copy puts
  the reply on the clipboard; editing the second message of a three-turn chat leaves two turns,
  the second with the new text and a new reply; a 20,000-character paste shows as one chip.
- `uv run pytest`, `npx vitest run`, `npm run lint`, `npm run build` all pass.
