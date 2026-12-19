# Chat UI Fixes (layer 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Icon feedback buttons, one busy ring, copy, edit and resend, and long paste as a file, on phone and web.

**Architecture:** UI changes live in `ui/src/features/chat/` and `ui/src/lib/`. Edit and resend is a server change in the message store: `Db.start_turn` marks the edited message and everything after it superseded in the same transaction that saves the new message, and every message read in `Db` skips superseded rows. The browser learns user message ids from history and from the `conversation` stream frame.

**Tech Stack:** Python 3 / FastAPI / SQLite (server), React 19 + TypeScript + Vite + vitest (UI), `lucide-react` (new).

**Spec:** `docs/superpowers/specs/2026-12-19-chat-ui-fixes-design.md`

## Global Constraints

- No feature flag for any of this (owner's rule: standard features are not flagged).
- Unknown or developer errors never reach the screen: use `errorText` / `GENERIC` ("Something went wrong. Try again.").
- Icon library: `lucide-react` only; every icon goes through `<Icon name=...>` in `ui/src/lib/icons.tsx`; drawn with `className="ic"` (existing stroke style, 1.5px) at size 20 unless the call passes `size`.
- Long paste threshold: more than 8,000 characters (same as `MAX_TEXT` in `server/api/chat.py`). File name `Pasted text.txt`, type `text/plain`.
- Edit never reverses an approved change; superseded rows stay in the database.
- Every task updates its flow doc in the same commit (`flow-docs` skill). Fixed tracker issues set to `fixed` with the commit hash in the same commit.
- Before editing, list the files and callers affected (AGENTS.md).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Checks: `uv run pytest`, `uv run ruff check .`, `cd ui && npx vitest run && npm run lint && npx tsc -b && npm run build`.

## Review Focus

1. Edit sent while another tab has a turn running in the same chat: 409 as today, nothing superseded. (Task 4 test.)
2. `edit_of` naming an assistant message, a message in another chat, or another account's message: 404, nothing changed. (Task 4 test.)
3. Old chats: user rows with no text and no files are skipped by `to_items` but still have ids; ids must stay paired with the right rows. (Task 4 test.)
4. Paste of exactly 8,000 characters stays in the box; 8,001 becomes a file. (Task 6 test.)
5. Ka opened over plain `http://` on the LAN (no `navigator.clipboard`): copy still works through the fallback. (Task 3 test.)

---

### Task 1: Lucide icons and feedback buttons

**Files:**
- Modify: `ui/package.json` (add `lucide-react`), `ui/src/lib/icons.tsx`, `ui/src/features/chat/Feedback.tsx`, `ui/src/styles.css`
- Test: `ui/src/features/chat/Feedback.test.tsx`, new `ui/src/lib/icons.test.tsx`
- Docs: `context/flows/chat/feedback.md`

**Interfaces:**
- Produces: `Icon({ name, size }: { name: IconName; size?: number })` and `type IconName` in `ui/src/lib/icons.tsx`. Names (existing kept, new added): `history`→`History`, `inbox`→`Inbox`, `sliders`→`SlidersHorizontal`, `plus`→`Plus`, `close`→`X`, `chevron`→`ChevronRight`, `send`→`ArrowUp`, `paperclip`→`Paperclip`, `mic`→`Mic`, `stop`→`Square`, `check`→`Check`, `dash`→`Minus`, `image`→`Image`, plus every other name the current file has (map each to its closest Lucide icon), and new `thumbsUp`→`ThumbsUp`, `thumbsDown`→`ThumbsDown`, `note`→`MessageSquare`, `copy`→`Copy`, `edit`→`Pencil`, `file`→`FileText`.

- [ ] **Step 1:** `cd ui && npm install lucide-react` (pin the caret version npm writes).
- [ ] **Step 2: Failing tests.**

```tsx
// icons.test.tsx
test('every icon name renders one svg with the ic class', () => {
  for (const name of ICON_NAMES) {
    const { container, unmount } = render(<Icon name={name} />)
    const svg = container.querySelector('svg')!
    expect(svg.classList.contains('ic')).toBe(true)
    expect(svg.getAttribute('width')).toBe('20')
    unmount()
  }
})
// Feedback.test.tsx (add)
test('rating buttons are icons with labels, not words', () => {
  render(<Feedback messageId={1} initial={{}} />, { wrapper })
  const up = screen.getByRole('button', { name: 'Good reply' })
  expect(up.querySelector('svg')).not.toBeNull()
  expect(up.textContent).toBe('')
})
```

`ICON_NAMES` is exported from `icons.tsx` as `Object.keys` of the map.

- [ ] **Step 3:** Run `npx vitest run src/lib/icons.test.tsx src/features/chat/Feedback.test.tsx`. Expected: FAIL.
- [ ] **Step 4: Implement.** Replace the path map in `icons.tsx` with a `Record<string, LucideIcon>`; `Icon` renders the component with `size`, `strokeWidth={1.5}`, `className="ic"`, `aria-hidden`. Feedback: Up/Down buttons show `thumbsUp` / `thumbsDown` icons (keep `aria-label` and `aria-pressed`); "Add a note" / "Edit note" becomes an icon button `note` with `aria-label` of the same words; "Send note" stays a text button. Styles: `.feedback` is a row of 28px square ghost buttons, `--t3` colour, `--t1` when `aria-pressed="true"`, under the reply, same on narrow screens; the note form stacks under the row.
- [ ] **Step 5:** Run the two tests, then all UI checks. Expected: PASS, lint clean, build OK.
- [ ] **Step 6:** Update `feedback.md` (icons, look), commit `feat(ui): Lucide icons; feedback buttons as icons`.

### Task 2: One busy ring

**Files:**
- Modify: `ui/src/features/chat/entityStyle.ts` (`entityMode`), `ui/src/features/chat/state.ts` (`pendingReply` only if Step 1's tests need it)
- Test: `ui/src/features/chat/entityStyle.test.ts`, `ui/src/features/chat/state.test.ts`
- Docs: `context/flows/chat/entity.md`

**Interfaces:** `entityMode(phase, hasItems, typing, listening?, ringInThread?)` keeps its signature.

- [ ] **Step 1: Failing tests.**

```ts
test('the entity stays docked while the thread shows the ring, searching too', () => {
  expect(entityMode('searching', true, false, false, true)).toBe('docked')
  expect(entityMode('thinking', true, false, false, true)).toBe('docked')
})
test('the ring stays in the thread through tool steps until a reply comes', () => {
  const items: ChatItem[] = [{ kind: 'user', text: 'q' }, { kind: 'tool', name: 'web_search', args: {}, result: 'r' }]
  expect(pendingReply(items, 'thinking')).toBe(true)
  expect(pendingReply(items, 'searching')).toBe(true)
  expect(pendingReply([...items, { kind: 'assistant', text: 'a' }], 'thinking')).toBe(false)
})
```

- [ ] **Step 2:** Run them. Expected: the `searching` case FAILS (returns `searching`).
- [ ] **Step 3:** `entityMode` returns `docked` when `ringInThread` is true and the phase is `thinking` or `searching`.
- [ ] **Step 4:** Run UI checks. Expected: PASS. Check in the browser (`npm run dev`, a question that searches the web): one ring under the sent message, the bottom entity docked and still.
- [ ] **Step 5:** Update `entity.md`, commit `fix(ui): one busy ring while Ka works`.

### Task 3: Copy a reply

**Files:**
- Create: `ui/src/lib/clipboard.ts`, `ui/src/lib/clipboard.test.ts`, `ui/src/features/chat/ReplyActions.tsx`
- Modify: `ui/src/features/chat/ChatPage.tsx` (assistant row), `ui/src/styles.css`
- Docs: `context/flows/chat/index.md`

**Interfaces:**
- Produces: `copyText(text: string): Promise<void>` (rejects when both paths fail); `ReplyActions({ text, children }: { text: string; children?: ReactNode })` — one row under a reply: copy button, then `children` (the `Feedback` buttons go here, so copy and thumbs share one row).

- [ ] **Step 1: Failing tests.**

```ts
test('copyText uses the clipboard API when there is one', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined)
  Object.assign(navigator, { clipboard: { writeText } })
  await copyText('hi')
  expect(writeText).toHaveBeenCalledWith('hi')
})
test('copyText falls back to execCommand without the clipboard API', async () => {
  Object.assign(navigator, { clipboard: undefined })
  document.execCommand = vi.fn().mockReturnValue(true)
  await copyText('hi')
  expect(document.execCommand).toHaveBeenCalledWith('copy')
})
test('copyText rejects when the fallback fails', async () => {
  Object.assign(navigator, { clipboard: undefined })
  document.execCommand = vi.fn().mockReturnValue(false)
  await expect(copyText('hi')).rejects.toThrow()
})
```

- [ ] **Step 2:** Run. Expected: FAIL (module missing).
- [ ] **Step 3:** Implement `copyText` (fallback: off-screen readonly `textarea`, select, `execCommand('copy')`, remove). `ReplyActions` copy button: `Icon name="copy"`, `aria-label="Copy reply"`; on success swaps to `check` with `aria-label="Copied"` for 1,500 ms; on failure a `role="alert"` with `GENERIC`. ChatPage assistant row renders `<ReplyActions text={it.text}>` with `Feedback` inside when `isAnswer(i)` and `messageId` is set; copy shows for every answer, even without a message id.
- [ ] **Step 4:** Run UI checks. Expected: PASS.
- [ ] **Step 5:** Update `chat/index.md`, commit `feat(ui): copy a reply`.

### Task 4: Edit and resend on the server

**Files:**
- Modify: `server/store/migrations.py` (`_m9_superseded`), `server/store/db.py` (`start_turn`, every message read), `server/api/chat.py` (`ChatBody.edit_of`, `conversation` frame), `server/api/conversations.py` (`to_items`, `get_conversation`)
- Test: `tests/store/test_turns.py`, `tests/store/test_migrations.py`, `tests/api/test_chat.py`
- Docs: `context/flows/ask-question.md`

**Interfaces:**
- Produces:
  - `messages.superseded_at text` (null = live). Migration `_m9_superseded` appended to `STEPS`.
  - `Db.start_turn(..., choice=None, edit_of: int | None = None) -> tuple[str, int]`. With `edit_of`, `conv_id` must be set and `edit_of` must be a live `role='user'` message of this account in that chat, else `KeyError`. It sets `superseded_at = now` on every live message of the chat with `id >= edit_of`, after the busy and duplicate checks and before inserting the new message, in the same transaction.
  - Every `select ... from messages` read in `db.py` for a chat's content (`messages`, `assistant_ids`, `search` through `message_fts` join on the message id, `conversations_on`, the `list_conversations` subqueries) adds `superseded_at is null`. Client-id duplicate check and trace lookup stay as they are.
  - `Db.user_ids(conv_id: str) -> list[int]`: ids of live user messages in order.
  - `ChatBody.edit_of: int | None = Field(default=None, ge=1)`. `edit_of` without `conversation_id` is a 422.
  - Stream frame `conversation` gains `message_id` (the new user message's id).
  - `to_items(messages, ids, feedback, user_ids=None)`: each user row takes the next id from `user_ids` (every user row consumes one, even when skipped) and the item gets `"id"`.

- [ ] **Step 1: Failing tests.**

```python
# tests/store/test_turns.py
def test_edit_supersedes_the_message_and_everything_after(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, m1 = db.start_turn(None, {"role": "user", "content": "one"}, "c1", [], NOW, 2)
    db.add_message(cid, {"role": "assistant", "content": "a1"}, NOW); db.end_turn(cid)
    _, m2 = db.start_turn(cid, {"role": "user", "content": "two"}, "c2", [], NOW, 2)
    db.add_message(cid, {"role": "assistant", "content": "a2"}, NOW); db.end_turn(cid)
    _, m3 = db.start_turn(cid, {"role": "user", "content": "two, fixed"}, "c3", [], NOW, 2, edit_of=m2)
    assert [m["content"] for m in db.messages(cid)] == ["one", "a1", "two, fixed"]
    assert db.user_ids(cid) == [m1, m3]
    assert len(db.assistant_ids(cid)) == 1
    assert db.search("two")[0].message_id == m3

def test_bad_edit_changes_nothing(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, m1 = db.start_turn(None, {"role": "user", "content": "one"}, "c1", [], NOW, 2)
    a = db.add_message(cid, {"role": "assistant", "content": "a1"}, NOW); db.end_turn(cid)
    other, o1 = db.start_turn(None, {"role": "user", "content": "x"}, "c9", [], NOW, 2); db.end_turn(other)
    for bad in (a, o1, 99999):
        with pytest.raises(KeyError):
            db.start_turn(cid, {"role": "user", "content": "new"}, None, [], NOW, 2, edit_of=bad)
    assert [m["content"] for m in db.messages(cid)] == ["one", "a1"]

def test_edit_while_a_turn_runs_is_busy_and_supersedes_nothing(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, m1 = db.start_turn(None, {"role": "user", "content": "one"}, "c1", [], NOW, 2)
    with pytest.raises(TurnBusy):
        db.start_turn(cid, {"role": "user", "content": "new"}, None, [], NOW, 2, edit_of=m1)
    assert [m["content"] for m in db.messages(cid)] == ["one"]
```

Use the real names of the store's assistant-message writer if `add_message` differs. `test_migrations.py`: a database at version 8 gains the column and keeps its rows. `tests/api/test_chat.py`:

```python
def test_edit_resends_and_history_shows_the_edited_thread(make_client, db):
    client = make_client([LOAD, Reply(text="first"), LOAD, Reply(text="second")])
    [(_, conv)] = [f for f in frames(client, {"text": "hi"}) if f[0] == "conversation"]
    items = client.get(f"/api/conversations/{conv['id']}").json()["items"]
    user_id = next(i["id"] for i in items if i["kind"] == "user")
    assert conv["message_id"] == user_id
    frames(client, {"conversation_id": conv["id"], "text": "hello", "edit_of": user_id})
    items = client.get(f"/api/conversations/{conv['id']}").json()["items"]
    said = [(i["kind"], i["text"]) for i in items if i["kind"] in ("user", "assistant")]
    assert said == [("user", "hello"), ("assistant", "second")]

def test_edit_of_unknown_message_is_404(make_client, db): ...  # 404, no new rows
def test_to_items_pairs_user_ids_past_empty_rows(): ...
    # [user "", user "a", assistant "b"] with user_ids [1, 2] -> the "a" item has id 2
```

Adjust the fake model list to the helper's real shape (`LOAD` is the first call of a turn in the existing tests).

- [ ] **Step 2:** `uv run pytest tests/store/test_turns.py tests/store/test_migrations.py tests/api/test_chat.py -q`. Expected: FAIL (no `edit_of`, no column).
- [ ] **Step 3:** Implement as the Interfaces block says. `chat.py` maps `KeyError` from an edit to 404 with detail `"That message can't be edited."`; the `conversation` frame sends `{"id": conv_id, "message_id": message_id}`.
- [ ] **Step 4:** Run the full `uv run pytest -q` and `uv run ruff check .`. Expected: all pass.
- [ ] **Step 5:** Update `ask-question.md` (superseded rows, `edit_of`, the frame), commit `feat(chat): edit and resend a message (server)`.

### Task 5: Edit and resend in the UI

**Files:**
- Modify: `ui/src/lib/stream.ts`, `ui/src/lib/api.ts` (conversation item type), `ui/src/features/chat/state.ts`, `ui/src/features/chat/ChatPage.tsx`, `ui/src/features/chat/Composer.tsx`, `ui/src/styles.css`
- Test: `ui/src/features/chat/state.test.ts`
- Docs: `context/flows/chat/index.md`

**Interfaces:**
- Consumes: Task 4's `message_id` on the `conversation` frame, `id` on user history items, `edit_of` on the request.
- Produces:
  - `ChatItem` user variant gains `messageId?: number`.
  - `ChatEvent` `conversation` gains `messageId?: number`; `reduce` sets it on the last user item.
  - New action `{ type: 'edit'; index: number; text: string; attachments?: AttachmentRef[] }`: items become `items.slice(0, index)` plus the new user item; phase `thinking`.
  - `ChatRequest.edit_of?: number`.

- [ ] **Step 1: Failing tests.**

```ts
test('conversation event gives the sent message its id', () => {
  const s = reduce(reduce(initialState, { type: 'send', text: 'q' }), { type: 'conversation', id: 'C-1', messageId: 7 })
  expect(s.items[0]).toMatchObject({ kind: 'user', messageId: 7 })
})
test('edit drops the message and everything after it', () => {
  const items: ChatItem[] = [
    { kind: 'user', text: 'a', messageId: 1 }, { kind: 'assistant', text: 'b' },
    { kind: 'user', text: 'c', messageId: 3 }, { kind: 'assistant', text: 'd' },
  ]
  const s = reduce({ ...initialState, items }, { type: 'edit', index: 2, text: 'c2' })
  expect(s.items.map((i) => i.kind === 'user' || i.kind === 'assistant' ? i.text : '')).toEqual(['a', 'b', 'c2'])
  expect(s.phase).toBe('thinking')
})
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. User rows with a `messageId` show an `edit` icon button (`aria-label="Edit message"`) while the phase is `idle`. Tapping it puts the text in the composer (the existing `fill` path) and shows a strip above the input: "Editing message" and a `close` button (`aria-label="Cancel edit"`). Sending in that state dispatches `edit` with the row's index and calls `streamChat` with `edit_of` and the row's attachment ids; cancel or switching chats clears edit mode. A 404 from the edit shows the server's detail through `errorText`.
- [ ] **Step 4:** UI checks pass. Browser check on a three-turn chat: edit the second message; two turns remain, the second with the new text and a new reply; reload shows the same.
- [ ] **Step 5:** Update `chat/index.md`; set F-003 in `context/features.md` to `in-progress` (copy and edit done; regenerate and search to come). Commit `feat(ui): edit and resend a message`.

### Task 6: Long paste becomes a file

**Files:**
- Modify: `ui/src/features/chat/attachments.ts`, `ui/src/features/chat/Composer.tsx`
- Test: `ui/src/features/chat/attachments.test.ts`
- Docs: `context/flows/attachments/upload.md`; tracker `context/issues/tracker.md` (KA-054 note)

**Interfaces:**
- Produces: `pastedFile(text: string): File | null` in `attachments.ts` (null at 8,000 characters or fewer) and `PASTE_LIMIT = 8000`.

- [ ] **Step 1: Failing tests.**

```ts
test('pastes over the limit become a text file, the limit itself does not', () => {
  expect(pastedFile('x'.repeat(8000))).toBeNull()
  const f = pastedFile('x'.repeat(8001))!
  expect([f.name, f.type, f.size]).toEqual(['Pasted text.txt', 'text/plain', 8001])
})
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** In the composer's `onPaste`, after the existing file check: `const f = pastedFile(e.clipboardData.getData('text'))`; when set, `preventDefault()` and `attach.onPick([f])`. Same guards as files (not while disabled or dictating).
- [ ] **Step 4:** UI checks pass. Browser check: paste 20,000 characters, one chip `Pasted text.txt`, send, Ka can read it.
- [ ] **Step 5:** Update `upload.md`; add a line to KA-054 that a long paste now attaches; commit `feat(ui): a long paste becomes a text file`.

### Task 7: Whole-branch check

- [ ] Run every check in Global Constraints. Expected: all pass.
- [ ] Browser check at phone width (375×812) and desktop: icons, one ring, copy, edit, long paste.
- [ ] Commit any doc fixes from the check.
