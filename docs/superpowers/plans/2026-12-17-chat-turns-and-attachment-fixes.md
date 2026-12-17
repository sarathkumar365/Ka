# Chat turns saved first, attachment fixes and dictation wave: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make a chat turn's claim one all-or-nothing transaction that saves the user message first, fix the attachment problems found on 17 Dec, and add a live dictation wave.

**Architecture:** `POST /api/chat` calls one new `Db.start_turn` (single `begin immediate` transaction: chat, user message, file links, turn row); the worker thread only adds the reply and calls `Db.end_turn`. Images decode in `server/sandbox.py`. The wave reads the recorded mic stream through a Web Audio `AnalyserNode` and draws on a canvas.

**Tech Stack:** FastAPI, SQLite (`sqlite3`), Pillow 13 + `pillow-heif`, React 19 + Vite, Web Audio API, pytest, vitest.

**Spec:** `docs/superpowers/specs/2026-12-17-chat-turns-and-attachment-fixes-design.md`

## Global Constraints

- New in-progress features go behind a flag in `config.yaml`, default off: `voice_wave`. The turn claim is a core change and is not flagged.
- When a flow changes, update its `context/flows/` doc in the same commit, with the `flow-docs` skill. Docs touched: `chat/index.md`, `chat/entity.md`, `ask-question.md`, `attachments/{index,upload,model,failures}.md`, `voice/index.md`, `context/index.md` (rows), `flags.md`.
- Every issue goes in `context/issues/tracker.md` as KA-046 to KA-053; set `fixed` with the commit hash.
- Tests: one per risky behaviour, never one per function. No personal data in tests.
- Kept error texts, exactly: `a turn is already running in this conversation` (409), `Another chat is still answering. Try again in a moment.` (429), `no such attachment` (404). New: `This message was already sent.` (409).
- `MAX_TURNS = 2` stays in `server/api/chat.py`. `INLINE_CHARS = 12_000`, new `INLINE_BUDGET = 40_000`. Wave: one bar every 50 ms, floor 0.02 RMS.
- Before editing a file, list its callers (repo rule); the Files blocks below already name them.

## Review Focus

1. A turn whose worker dies before `finally` (thread killed by restart): the chat must accept a new message after restart. Test in Task 3.
2. A chat sent while another tab is mid-turn in the same chat: 409, nothing saved. Test in Task 2.
3. An HEIC or MPO photo from a phone: accepted, shown, sent to the model as JPEG. Test in Task 4.
4. Many small documents in one chat: the model call stays within the budget. Test in Task 5.
5. Dictating while a photo still uploads, and the upload fails: the words are not lost. Test in Task 6.

---

### Task 1: Land the 17 Dec fixes and log the issues

The main checkout holds uncommitted fixes (paste, drag and drop, eager thumbnails, one thinking ring) in `ui/src/features/chat/{AttachmentChips.tsx,ChatPage.tsx,Composer.tsx,attachments.ts,attachments.test.ts,entityStyle.ts,entityStyle.test.ts}`, `ui/src/styles.css`, and `context/flows/{attachments/upload.md,chat/entity.md,chat/index.md}`.

**Files:**
- Modify: `context/issues/tracker.md` (append KA-046 to KA-053)

- [ ] **Step 1: Carry the work into the branch.** In the main checkout: `git stash`; create the worktree branch from `main`; in the worktree `git stash pop`.
- [ ] **Step 2: Append tracker entries**, bucket and evidence as the tracker's other entries, status `open` except where noted:
  - KA-046 Image missing in a reopened chat (lazy thumbnail above the fold never loads). Status `fixed` in this commit.
  - KA-047 No paste or drag and drop of files on a computer. `fixed` in this commit.
  - KA-048 Two thinking rings while Ka answers. `fixed` in this commit.
  - KA-049 Turn claim not atomic: empty chat on refused files, files linked to a chat with no message after a failure, double send runs twice, running-turn lock lost on restart.
  - KA-050 Photos decoded in the server process, not the sandbox.
  - KA-051 Normal phone formats refused (MPO, HEIC; also GIF, BMP, TIFF, AVIF).
  - KA-052 Dictated message sent without files still uploading.
  - KA-053 Broken thumbnails in old chats with flag `attachments` off; images re-read on every model call; no budget for whole documents.
- [ ] **Step 3: Run** `cd ui && npx vitest run`. Expected: 63 passed.
- [ ] **Step 4: Commit** `fix(chat): paste and drop files, eager thumbnails, one thinking ring` (stash contents + tracker). Fill the hash into KA-046..048 with `git commit --amend --no-edit` after reading it.

### Task 2: Turn claim in the store

**Files:**
- Modify: `server/store/migrations.py` (add `_m7_turns`, append to `STEPS`)
- Modify: `server/store/db.py` (`add_message` split into `_insert_message`; new `start_turn`, `end_turn`, `clear_turns`; exceptions)
- Test: `tests/store/test_turns.py` (new)

**Interfaces:**
- Produces: `class TurnBusy(Exception)`, `class TooManyTurns(Exception)`, `class DuplicateMessage(Exception)` in `server/store/db.py`.
- Produces: `Db.start_turn(self, conv_id: str | None, message: dict, client_id: str | None, attachment_ids: list[str], now: datetime, max_turns: int) -> tuple[str, int]` returns `(conv_id, message_id)`; raises the three above or `KeyError("no such attachment")`.
- Produces: `Db.end_turn(self, conv_id: str) -> None`; `Db.clear_turns(self) -> int` (all users; for `Db.system`).
- Produces: `Db._insert_message(self, conv_id, message, now, trace_id=None, client_id=None) -> int`, no transaction of its own; `add_message` wraps it in `with self.conn`.

- [ ] **Step 1: Write the failing tests**

```python
def test_turn_claim_is_all_or_nothing(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    other = db.new_conversation(NOW)
    db.add_attachment(_att("A-1", conversation_id=other))  # already in another chat
    before = db.conn.execute("select count(*) from conversations").fetchone()[0]
    with pytest.raises(KeyError):
        db.start_turn(None, {"role": "user", "content": "hi"}, "c1", ["A-1"], NOW, 2)
    assert db.conn.execute("select count(*) from conversations").fetchone()[0] == before
    assert db.conn.execute("select count(*) from messages").fetchone()[0] == 0
    assert db.conn.execute("select count(*) from turns").fetchone()[0] == 0

    db.add_attachment(_att("A-2"))
    cid, mid = db.start_turn(None, {"role": "user", "content": "hi"}, "c2", ["A-2"], NOW, 2)
    assert db.messages(cid)[0]["content"] == "hi"
    assert db.get_attachment("A-2").conversation_id == cid
    assert db.conn.execute("select message_id from attachments where id='A-2'").fetchone()[0] == mid
    with pytest.raises(TurnBusy):
        db.start_turn(cid, {"role": "user", "content": "again"}, "c3", [], NOW, 2)
    with pytest.raises(DuplicateMessage):
        db.start_turn(None, {"role": "user", "content": "hi"}, "c2", [], NOW, 2)
    db.start_turn(None, {"role": "user", "content": "b"}, "c4", [], NOW, 2)
    with pytest.raises(TooManyTurns):
        db.start_turn(None, {"role": "user", "content": "c"}, "c5", [], NOW, 2)
    db.end_turn(cid)
    db.start_turn(cid, {"role": "user", "content": "again"}, "c6", [], NOW, 2)  # free again
    assert Db.system(tmp_path / "ka.db").clear_turns() == 2
```

`_att(id, conversation_id=None)` builds an `Attachment` like `tests/store/test_attachments.py` does; `NOW = datetime(2026, 12, 17, 10, 0)`.

- [ ] **Step 2: Run** `uv run pytest tests/store/test_turns.py -q`. Expected: FAIL, `ImportError` on `TurnBusy`.
- [ ] **Step 3: Implement `_m7_turns`**: `alter table messages add column client_id text` (skip when `_columns` has it); `create unique index if not exists messages_client on messages(user_id, client_id) where client_id is not null`; `alter table attachments add column message_id integer` (same guard); `create table if not exists turns (conversation_id text primary key, user_id text not null, started_at text not null)`.
- [ ] **Step 4: Implement the store methods.** `start_turn` opens with `self.conn.execute("begin immediate")` and ends with commit, rolling back on any exception. Order: turn row for `conv_id` exists → `TurnBusy`; `count(*) from turns where user_id=?` ≥ `max_turns` → `TooManyTurns`; `client_id` exists for this user → `DuplicateMessage`; `conv_id` given but not this user's → `KeyError("no such conversation")`; create conversation if `conv_id` is None (same id format as `new_conversation`); `_insert_message(..., client_id=client_id)`; for each attachment the existing conditional update plus `message_id=?`, rowcount 0 → `KeyError("no such attachment")`; insert turn row; `insert or ignore into private_conversations` when any file has `statement`. `bind_attachments` is deleted; grep `bind_attachments` and move its callers (only `server/api/chat.py`, changed in Task 3) and its test in `tests/store/test_attachments.py` to `start_turn`.
- [ ] **Step 5: Run** `uv run pytest tests/store -q`. Expected: PASS.
- [ ] **Step 6: Flow docs** (`flow-docs`): `attachments/upload.md` (files linked to a message, inside the turn claim); `ask-question.md` (store section: `turns` table, `client_id`).
- [ ] **Step 7: Commit** `feat(store): one-transaction turn claim with message id and turn lease`.

### Task 3: Chat API uses the claim; browser sends a message id

**Files:**
- Modify: `server/api/chat.py:25-104` (`ChatBody.client_id`; replace lock/running/count block with `start_turn`; `finally` calls `end_turn`)
- Modify: `server/agent/loop.py:78-160` (`run_turn` and `_turn` gain `message_saved: bool = False`)
- Modify: `server/api/app.py:139-153` (drop `running`, `lock`, `turns_by_user`; call `Db.system(cfg.db_path).clear_turns()` next to `fail_interrupted_intake_jobs`)
- Unchanged callers of `run_turn`: `server/chat.py:55`, `server/loops/agent_task.py:50` (default `message_saved=False`).
- Create: `ui/src/lib/ids.ts`; Modify: `ui/src/features/chat/ChatPage.tsx` (`send`), `ui/src/lib/stream.ts` body type if typed there
- Test: `tests/api/test_chat.py`, `tests/api/test_chat_limits.py`

**Interfaces:**
- Consumes: Task 2's `start_turn`, `end_turn`, `clear_turns`, exceptions.
- Produces: `ChatBody.client_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{8,64}$")`.
- Produces: `run_turn(..., message_saved: bool = False)`; when true the user message is the last stored one and is not inserted again (`start = len(db.messages(conv_id)) - 1`).
- Produces: `newClientId(): string` in `ui/src/lib/ids.ts` — 32 hex characters from `crypto.getRandomValues`.

- [ ] **Step 1: Write the failing tests** (replace the two that poke `app_state.running` / `turns_by_user`)

```python
def test_failed_reply_keeps_message_and_files(make_client, db, upload_png):
    client = make_client([AdapterError("down")])
    att = upload_png(client)  # existing helper style in tests/api/test_attachments.py
    ev = frames(client, {"text": "what is this", "attachments": [att], "client_id": "c-0001abcd"})
    cid = next(d["id"] for e, d in ev if e == "conversation")
    items = client.get(f"/api/conversations/{cid}").json()["items"]
    assert items[0]["text"] == "what is this" and items[0]["attachments"][0]["id"] == att
    r = client.post("/api/chat", json={"text": "x", "client_id": "c-0001abcd"})
    assert (r.status_code, r.json()["detail"]) == (409, "This message was already sent.")


def test_running_turn_409_survives_in_db_and_clears_on_restart(make_client, db, cfg):
    client = make_client()
    cid, _ = db.start_turn(None, {"role": "user", "content": "x"}, None, [], NOW, 2)
    assert client.post("/api/chat", json={"conversation_id": cid, "text": "y"}).status_code == 409
    restarted = make_client([Reply(text="ok")])  # new app: lifespan clears turns
    assert restarted.post("/api/chat", json={"conversation_id": cid, "text": "y"}).status_code == 200
```

In `test_chat_limits.py` set up the two running turns with `db.start_turn` twice instead of `turns_by_user`. If `make_client` does not run the app lifespan, use the fixture that does (check `tests/conftest.py`).

- [ ] **Step 2: Run** `uv run pytest tests/api/test_chat.py tests/api/test_chat_limits.py -q`. Expected: FAIL (409 missing for duplicate; message lost after failure).
- [ ] **Step 3: Implement.** In `chat()`: keep the 404 checks for an unknown conversation and the flag check for attachments; build the user message (`content`, `attachments` refs as today); call `start_turn(body.conversation_id, message, body.client_id, body.attachments, datetime.now(), MAX_TURNS)`; map `TurnBusy`/`DuplicateMessage` → 409, `TooManyTurns` → 429, `KeyError` → 404, with the exact texts in Global Constraints. Pass `message_saved=True` to `run_turn`. `_release` becomes `db.end_turn(conv_id)` in the worker's `finally`, on its own connection if `db` failed to open.
- [ ] **Step 4: Browser:** `send` adds `client_id: newClientId()` to the body.
- [ ] **Step 5: Run** `uv run pytest -q` (whole suite: approvals and disconnect tests touch the turn state) and `cd ui && npx vitest run && npx tsc -b`. Expected: all pass.
- [ ] **Step 6: Flow docs:** `chat/index.md` (diagram: claim before thread; failure table: duplicate 409, restart), `ask-question.md` (user message saved by the API for web turns).
- [ ] **Step 7: Commit** `feat(chat): save the user message in the turn claim; idempotent sends`. Set KA-049 `fixed`.

### Task 4: Images in the sandbox, normal formats

**Files:**
- Modify: `server/attachments/ingest.py:25-75,115-160` (`IMAGE_FORMATS`, `_image`, `save_upload`)
- Modify: `pyproject.toml` (add `pillow-heif`), `uv.lock`
- Modify: `ui/src/features/chat/attachments.ts` (`ACCEPT` adds `.heic,.heif`)
- Test: `tests/attachments/test_ingest.py`

**Interfaces:**
- Produces: `_image(name: str, data: bytes) -> tuple[bytes, str, str]` unchanged signature; called only as `run_limited(_image, name, data)` from `save_upload`. `SandboxError` maps to `AttachmentError(f"{name}: could not read this image")`.

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.parametrize("fmt", ["MPO", "GIF", "BMP", "TIFF", "AVIF", "HEIF"])
def test_phone_and_common_formats_are_accepted(cfg, db, fmt):
    import pillow_heif; pillow_heif.register_heif_opener()
    img = Image.new("RGB", (40, 30), "red")
    buf = io.BytesIO()
    img.save(buf, fmt, **({"save_all": True, "append_images": [img]} if fmt == "MPO" else {}))
    a = save_upload(cfg, db, f"photo.{fmt.lower()}", buf.getvalue(), NOW)
    assert a.kind == "image" and a.mime in ("image/jpeg", "image/png")
    assert Image.open(cfg.attachments_dir / a.path).size == (40, 30)


def test_image_decode_runs_in_the_sandbox(cfg, db, monkeypatch):
    seen = []
    monkeypatch.setattr(ingest, "run_limited", lambda fn, *a, **k: seen.append(fn) or fn(*a))
    save_upload(cfg, db, "x.png", _png(), NOW)
    assert ingest._image in seen
```

- [ ] **Step 2: Run** `uv run pytest tests/attachments/test_ingest.py -q`. Expected: FAIL (`unsupported image type` for MPO and others; `_image` not in `seen`).
- [ ] **Step 3: Implement.** `uv add "pillow-heif>=0.18"`. In `_image`, call `pillow_heif.register_heif_opener()` first (child process imports fresh). Accepted formats: `JPEG, MPO, PNG, WEBP, GIF, BMP, TIFF, AVIF, HEIF`. Output PNG when `img.mode in ("RGBA", "LA")` or `"transparency" in img.info`, else JPEG quality 85. `img.seek(0)` before converting multi-frame files. `save_upload` wraps the call in `run_limited`.
- [ ] **Step 4: Run** the test file. Expected: PASS. Then `uv run pytest tests/attachments -q`.
- [ ] **Step 5: Flow docs:** `attachments/upload.md` (formats, sandbox), `attachments/failures.md` (sandbox timeout row).
- [ ] **Step 6: Commit** `fix(attachments): decode photos in the sandbox; accept MPO, HEIC and common formats`. Set KA-050, KA-051 `fixed`.

### Task 5: Model copy reads each image once and budgets whole documents

**Files:**
- Modify: `server/attachments/expand.py:10-120` (`INLINE_BUDGET`, cache parameter, newest-first budget)
- Modify: `server/agent/loop.py` (`_turn` creates one `image_cache: dict[str, dict] = {}` and passes it to every `expand` call)
- Test: `tests/attachments/test_expand.py`

**Interfaces:**
- Produces: `expand(messages: list[dict], db: Db, cfg: Config, cache: dict[str, dict] | None = None) -> list[dict]`; `INLINE_BUDGET = 40_000`.

- [ ] **Step 1: Write the failing tests**

```python
def test_whole_documents_share_one_budget(cfg, db):
    ids = [_doc(cfg, db, f"d{i}.txt", "x" * 12_000) for i in range(4)]  # oldest first
    msgs = [{"role": "user", "content": "", "attachments": [_ref(i)]} for i in ids]
    out = expand(msgs, db, cfg)
    whole = [m for m in out if "x" * 12_000 in json.dumps(m)]
    assert len(whole) == 3 and "x" * 12_000 not in json.dumps(out[0])  # oldest is the outline


def test_an_image_is_read_once_per_turn(cfg, db):
    att = _photo(cfg, db)
    msgs = [{"role": "user", "content": "", "attachments": [_ref(att)]}]
    cache: dict = {}
    first = expand(msgs, db, cfg, cache)
    (cfg.attachments_dir / db.get_attachment(att).path).unlink()
    assert expand(msgs, db, cfg, cache) == first
```

- [ ] **Step 2: Run** `uv run pytest tests/attachments/test_expand.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Before building parts, walk the attachment refs newest to oldest and pick the set of document ids that go whole (`chars <= INLINE_CHARS` and fit the remaining budget); `_document` takes that set instead of testing `INLINE_CHARS` alone. `_image_part` looks up and stores by stored path in `cache`.
- [ ] **Step 4: Run** `uv run pytest tests/attachments tests/agent -q`. Expected: PASS.
- [ ] **Step 5: Flow docs:** `attachments/model.md` (budget, per-turn cache).
- [ ] **Step 6: Commit** `perf(attachments): read images once per turn; one budget for whole documents`.

### Task 6: Composer waits for uploads on dictation; names when the flag is off

**Files:**
- Modify: `ui/src/features/chat/attachments.ts` (new `dictationAction`)
- Modify: `ui/src/features/chat/ChatPage.tsx` (dictation `onText` goes through `dictationAction`; pending text in a ref; effect on `files.uploading`)
- Modify: `ui/src/features/chat/Composer.tsx` (new prop `fill?: { text: string; key: number }` sets the box text when `key` changes)
- Modify: `ui/src/features/chat/AttachmentChips.tsx` (`SentAttachments` gains `canShow: boolean`)
- Test: `ui/src/features/chat/attachments.test.ts`

**Interfaces:**
- Produces: `dictationAction(uploading: boolean, failed: boolean): 'send' | 'wait' | 'fill'` — `wait` while uploading, then `fill` if any failed, else `send`.
- Produces: `SentAttachments({ items, canShow }: { items: AttachmentRef[]; canShow: boolean })`; `canShow=false` renders each file as a plain name with no `img` and no link.

- [ ] **Step 1: Write the failing tests**

```ts
test('a dictated message waits for uploads and never drops the words', () => {
  expect(dictationAction(true, false)).toBe('wait')
  expect(dictationAction(false, false)).toBe('send')
  expect(dictationAction(false, true)).toBe('fill')
})

test('with attachments off, a sent image shows as its name', () => {
  render(<SentAttachments items={[{ id: 'A-1', kind: 'image', name: 'p.jpg' }]} canShow={false} />)
  expect(screen.queryByRole('img')).toBeNull()
  expect(screen.getByText('p.jpg')).toBeTruthy()
})
```

(The second test goes in a new `AttachmentChips.test.tsx` with `// @vitest-environment jsdom`.)

- [ ] **Step 2: Run** `cd ui && npx vitest run src/features/chat`. Expected: FAIL.
- [ ] **Step 3: Implement.** `fill` shows the notice `A file didn't upload. Your words are in the box.` through the existing `error` dispatch. `ChatPage` passes `canShow={attachOn}`.
- [ ] **Step 4: Run** `npx vitest run && npx tsc -b && npm run lint`. Expected: pass, no new warnings.
- [ ] **Step 5: Flow docs:** `attachments/upload.md` (dictation with files, flag off), `voice/index.md` (dictation waits for uploads).
- [ ] **Step 6: Commit** `fix(chat): dictation waits for uploads; file names when attachments are off`. Set KA-052, KA-053 `fixed`.

### Task 7: Dictation wave (flag `voice_wave`)

**Files:**
- Modify: `server/flags.py` (add `"voice_wave": FlagInfo("Live sound wave while dictating")`), `config.example.yaml` (`voice_wave: false` under `voice`)
- Create: `ui/src/features/voice/wave.ts`, `ui/src/features/voice/Wave.tsx`, `ui/src/features/voice/wave.test.ts`
- Modify: `ui/src/features/voice/recorder.ts` (`startRecording(audio?: AudioContext)`; `Recording.level(): number`)
- Modify: `ui/src/features/voice/useDictation.ts` (create and `resume()` an `AudioContext` inside `toggle` when the wave is on; expose `level`)
- Modify: `ui/src/features/chat/Composer.tsx`, `ChatPage.tsx` (render `<Wave>` after the timer while recording or sending, flag on), `ui/src/styles.css` (`.wave`)

**Interfaces:**
- Produces: `rms(samples: Float32Array): number`; `barHeight(level: number, floor = 0.02): number` returning 0 under the floor, else `Math.min(1, Math.sqrt((level - floor) / 0.2))`.
- Produces: `Recording.level(): number` (RMS of the latest analyser frame, 0 when no analyser).
- Produces: `useDictation(...)` returns `{ state, seconds, toggle, discard, level: () => number }`; `useDictation(onText, onNotice, wave = false)`.
- Produces: `Wave({ level, frozen }: { level: () => number; frozen: boolean })`.

- [ ] **Step 1: Write the failing test**

```ts
test('speech rises, pauses are flat', () => {
  expect(barHeight(0)).toBe(0)
  expect(barHeight(0.019)).toBe(0)
  expect(barHeight(0.5)).toBe(1)
  const mid = barHeight(0.07)
  expect(mid).toBeGreaterThan(0.3)
  expect(mid).toBeLessThan(1)
  expect(rms(new Float32Array([0.5, -0.5, 0.5, -0.5]))).toBeCloseTo(0.5)
})
```

- [ ] **Step 2: Run** `cd ui && npx vitest run src/features/voice`. Expected: FAIL (no `wave.ts`).
- [ ] **Step 3: Implement.** Recorder: `audio.createMediaStreamSource(stream)` into an `AnalyserNode` (`fftSize` 1024, no output connection); `level()` reads `getFloatTimeDomainData` and returns `rms`; release disconnects the source and closes the context. `Wave`: canvas, `requestAnimationFrame` loop, push `barHeight(level())` every 50 ms into a ring buffer sized to the canvas width, draw bars right-aligned, a dot for 0; `frozen` stops pushing. Colour from the CSS token `--t2`.
- [ ] **Step 4: Run** `npx vitest run && npx tsc -b && npm run lint`. Expected: pass.
- [ ] **Step 5: Manual check** (browser pane, throwaway server as on 17 Dec): wave moves with sound, flat in silence. The owner checks on the iPhone.
- [ ] **Step 6: Flow docs:** `voice/index.md` (wave, why the context is made in the tap), `chat/entity.md` (wave beside the timer), `flags.md`, `context/index.md` voice row if files change.
- [ ] **Step 7: Commit** `feat(voice): live wave while dictating (flag voice_wave)`.

### Task 8: Wrap up

- [ ] **Step 1:** Fill commit hashes into KA-049..053; `context/features.md` F-001/F-002 note the 17 Dec fixes.
- [ ] **Step 2: Run** `uv run pytest -q`, `uv run ruff check .`, `cd ui && npx vitest run && npx tsc -b && npm run lint && npm run build`. Expected: all pass.
- [ ] **Step 3: Commit** `docs: tracker hashes and backlog for turn claim and attachment fixes`.
