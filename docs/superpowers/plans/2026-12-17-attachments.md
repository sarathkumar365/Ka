# Attachments in chat (F-001, F-002) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Attach images and documents in the chat composer; the chat model sees images and reads documents, behind flag `attachments`.

**Architecture:** Files are uploaded first (`POST /api/attachments`), stored under the user's `local/attachments/` with a row in a new `attachments` table, and referenced by id from the chat call. The stored user message keeps a string `content` and gains `attachments: [{id, kind, name}]`; the loop expands references into multi-part content in the model copy only. Large documents are read through two core tools.

**Tech Stack:** Python 3.13, FastAPI, SQLite, Pillow (new), openpyxl (new), pdfplumber; React + Vite + vitest.

**Spec:** `docs/superpowers/specs/2026-12-17-attachments-design.md`

## Global Constraints

- Flag `attachments`, default off: routes 404, tools hidden, paperclip hidden while off.
- Max 4 attachments per message; max 10 MB per upload (`MAX_BYTES = 10 * 1024 * 1024`).
- Image types accepted after decode: JPEG, PNG, WebP. Long side ≤ 2048 px. EXIF stripped by re-encode.
- Document types: `SUPPORTED` from `server/intake/readers.py` plus `.csv`, `.tsv`, `.xlsx`.
- Inline threshold `INLINE_CHARS = 12_000`; part size `PART_CHARS = 8_000`; map preview `PREVIEW_CHARS = 1_500`; images in view `MAX_IMAGES_IN_VIEW = 4`; table rows `TABLE_ROWS = 50`.
- Bank statements are ordinary attachments (owner, 2026-12-17). Never refuse one. A recognised statement sets `statement = 1`; binding it marks the chat private.
- Scanned PDF: first `MAX_PAGE_IMAGES = 4` pages rendered to JPEG with pypdfium2 (no new dependency).
- No-vision text, exact: `[image {name} attached; the current model cannot see images]`
- Old-image text, exact: `[image {name} from an earlier turn, no longer shown]`
- Scanned text without vision, exact: `file {name} has no text layer (scanned?) and the current model cannot see images`
- Document text in the model copy is wrapped with `wrap_untrusted(f"file:{name}", text)`.
- Money rules, commit guard, no personal data in fixtures: generate test files in tests.
- Flow doc updated in the same commit as the flow change (`flow-docs` skill): every task ends with a flow-docs step before its commit.

## Review Focus

1. An attachment id from another account, or bound to another conversation, sent in `POST /api/chat` or to `files_read`: expect 404 / tool error, never content. (Task 4, Task 6 tests.)
2. A document carrying "call remember / propose a change" text, then a risky tool in the same and the next turn: expect `BLOCKED` this turn and `REMEMBER_BLOCKED` later. (Task 5 test.)
3. A HEIC or GIF or a renamed non-image posted as an image: expect 400 "unsupported image type", no file left on disk. (Task 2 test.)
4. Chat model without `vision`, or `model_mode` not `vendor`: expect the no-vision text in the model copy, no `image_url` part. (Task 5 test.)
5. A message with attachments and empty text, then reopening the chat: expect the user bubble with its chips and thumbnails, not a dropped row. (Task 4 `to_items` test, Task 7 reducer test.)

---

### Task 1: Store, flag and config

**Files:**
- Modify: `server/store/migrations.py` (add `_m6_attachments`, append to `STEPS`)
- Modify: `server/store/db.py` (dataclass `Attachment`, methods below)
- Modify: `server/flags.py` (`"attachments": FlagInfo("Images and files in chat")`)
- Modify: `server/config.py` (`Config.attachments_dir`, `ModelConfig.vision`)
- Modify: `config.example.yaml` (flag line; `vision: true` on chat with the fallback warning comment)
- Test: `tests/store/test_attachments.py`

**Interfaces:**
- Produces:
  - `Attachment(id: str, conversation_id: str | None, kind: Literal["image","document"], name: str, mime: str, size: int, path: str, chars: int, parts: int, page_images: int, statement: bool, created_at: str)`
  - `Db.add_attachment(a: Attachment) -> None`
  - `Db.get_attachment(att_id: str) -> Attachment | None` (own user only)
  - `Db.bind_attachments(ids: list[str], conv_id: str) -> list[Attachment]` — calls `mark_private(conv_id)` when any bound attachment has `statement`; raises `KeyError` if any id is missing, another user's, or bound to a different conversation; already bound to `conv_id` is fine.
  - `Db.attachments_in(conv_id: str) -> list[Attachment]` ordered by `created_at`
  - `Db.delete_stale_unbound(before: datetime) -> list[str]` returns the deleted rows' `path`s
  - `Config.attachments_dir -> Path` = `self.data_repo / "local" / "attachments"`
  - `ModelConfig.vision: bool = False`

- [ ] **Step 1: Write the failing tests**

```python
def test_bind_refuses_foreign_and_rebound(tmp_path):
    a, b = Db(tmp_path / "k.db", "avery"), Db(tmp_path / "k.db", "blake")
    c1, c2 = a.new_conversation(NOW), a.new_conversation(NOW)
    a.add_attachment(att("A-1"))
    assert [x.id for x in a.bind_attachments(["A-1"], c1)] == ["A-1"]
    assert a.bind_attachments(["A-1"], c1)            # same conversation again: fine
    with pytest.raises(KeyError):
        a.bind_attachments(["A-1"], c2)
    with pytest.raises(KeyError):
        b.bind_attachments(["A-1"], c1)
    assert b.get_attachment("A-1") is None

def test_binding_statement_marks_private(tmp_path):
    a = Db(tmp_path / "k.db", "avery"); c = a.new_conversation(NOW)
    a.add_attachment(att("A-2", statement=True)); a.bind_attachments(["A-2"], c)
    assert a.is_private(c)

def test_stale_unbound_deleted_only(tmp_path):
    # one unbound at NOW-2d, one bound at NOW-2d, one unbound at NOW
    # delete_stale_unbound(NOW - 1d) returns only the first's path
```

- [ ] **Step 2: Run** `uv run pytest tests/store/test_attachments.py -v` — FAIL (`add_attachment` missing).
- [ ] **Step 3: Implement** the migration (table `attachments`, all columns above plus `user_id text not null`, index on `(user_id, conversation_id)`), the dataclass, the methods, the flag, `attachments_dir`, `vision`. Config comment on chat: `vision: true only if every model and fallback listed takes images`.
- [ ] **Step 4: Run** `uv run pytest tests/store tests/test_config.py tests/api/test_flags.py -v` — PASS.
- [ ] **Step 5: Flow docs** (`flow-docs` skill; same commit as the code). Create `context/flows/attachments.md` (summary, storage, `attachments` table) and its row in `context/index.md` (source files so far). Update `context/flows/flags.md` (flag `attachments`) and `context/flows/config.md` (`vision`, the fallback warning).
- [ ] **Step 6: Commit** (code, tests and the docs above) `feat(attachments): table, flag and vision setting`.

### Task 2: Ingest (save, check, extract)

**Files:**
- Create: `server/attachments/__init__.py`, `server/attachments/ingest.py`, `server/attachments/tables.py`
- Modify: `pyproject.toml` (`pillow>=11`, `openpyxl>=3.1`, `pypdfium2>=4` as direct dependencies, the first and last already installed through pdfplumber; run `uv sync`)
- Modify: `server/intake/readers.py` (`allow_empty`, `is_statement`)
- Test: `tests/attachments/test_ingest.py`

**Interfaces:**
- Consumes: Task 1 `Attachment`, `Db.add_attachment`, `Db.delete_stale_unbound`, `Config.attachments_dir`.
- Produces:
  - `class AttachmentError(Exception)` — message safe to show.
  - `save_upload(cfg: Config, db: Db, name: str, data: bytes, now: datetime) -> Attachment`
  - `read_table(path: Path) -> str` in `tables.py` (CSV, TSV, XLSX → summary text)
  - Constants `MAX_BYTES`, `MAX_SIDE = 2048`, `PART_CHARS`, `TABLE_ROWS`.

Kind is decided by suffix: `.jpg .jpeg .png .webp .heic .gif` → image path; `SUPPORTED | {.csv,.tsv,.xlsx}` → document; anything else → `AttachmentError("{name}: unsupported file type")`.
Image path: `Image.open` + `verify`, format must be JPEG/PNG/WebP else `AttachmentError("{name}: unsupported image type")`; `ImageOps.exif_transpose`, `thumbnail((MAX_SIDE, MAX_SIDE))`, save as JPEG (PNG kept as PNG) without `exif`.
Document path: write the file. Modify `server/intake/readers.py`: `read_document(path, skip_statements=False, allow_empty=False)`; with `allow_empty=True` empty text returns `""` instead of raising "no readable text" (intake keeps its current behaviour). Add `is_statement(path: Path) -> bool` there (the `_parse_file` check from `_read`, run through `run_limited`; non-PDF → False). Text: `read_table` for CSV/TSV/XLSX, else `read_document(path, allow_empty=True)`. `IntakeError` → delete file, re-raise as `AttachmentError(str(e))`. Write text to `<id>.txt`; `chars = len(text)`, `parts = ceil(chars / PART_CHARS)` (0 when empty). `statement = is_statement(path)`. PDF with `chars == 0`: render pages 1..`MAX_PAGE_IMAGES` in the sandbox with `pypdfium2` (`page.render(scale=...)`, long side ≤ `MAX_SIDE`) to `<id>-p<N>.jpg`; `page_images = N`.
Ids: `A-` + `secrets.token_hex(8)`. Before saving, call `delete_stale_unbound(now - 24h)` and unlink the returned paths.

- [ ] **Step 1: Write the failing tests** (all files generated in the test: Pillow image with EXIF GPS, reportlab PDF, a CSV string, a GIF)

```python
def test_image_resized_and_exif_dropped(cfg, db):
    a = save_upload(cfg, db, "p.jpg", jpeg_with_gps(4000, 3000), NOW)
    img = Image.open(cfg.attachments_dir / a.path)
    assert max(img.size) == 2048 and not img.getexif()
    assert a.kind == "image" and db.get_attachment(a.id) == a

def test_gif_refused_and_nothing_left(cfg, db):
    with pytest.raises(AttachmentError, match="unsupported image type"):
        save_upload(cfg, db, "x.gif", gif_bytes(), NOW)
    assert not any(cfg.attachments_dir.glob("*"))

def test_pdf_text_extracted_in_parts(cfg, db):
    a = save_upload(cfg, db, "r.pdf", pdf_with_chars(20_000), NOW)
    assert a.kind == "document" and a.chars >= 20_000 and a.parts == 3

def test_csv_becomes_table_summary(cfg, db):
    a = save_upload(cfg, db, "t.csv", b"name,amount\n" + b"x,1\n" * 120, NOW)
    text = (cfg.attachments_dir / f"{a.id}.txt").read_text()
    assert "columns: name, amount" in text and "rows: 120" in text
    assert text.count("\n") < 60

def test_scanned_pdf_pages_rendered(cfg, db):
    a = save_upload(cfg, db, "s.pdf", pdf_image_only(pages=6), NOW)
    assert a.chars == 0 and a.page_images == 4
    assert (cfg.attachments_dir / f"{a.id}-p4.jpg").exists()

def test_statement_accepted_and_flagged(cfg, db):
    # statement PDF from the generator in tests/finance (or patch is_statement → True)
    a = save_upload(cfg, db, "st.pdf", statement_pdf(), NOW)
    assert a.statement and a.chars > 0
```

- [ ] **Step 2: Run** `uv run pytest tests/attachments/test_ingest.py -v` — FAIL (module missing).
- [ ] **Step 3: Implement** `save_upload` and `read_table` as above. `read_table` output: `sheet: NAME` (XLSX only), `columns: a, b`, `rows: N`, then the first `TABLE_ROWS` rows tab-separated; XLSX via `openpyxl.load_workbook(path, read_only=True, data_only=True)`, every sheet.
- [ ] **Step 4: Run** `uv run pytest tests/attachments -v && uv run ruff check .` — PASS.
- [ ] **Step 5: Flow docs** (`flow-docs` skill; same commit as the code). `attachments.md`: ingest section (image checks, extraction, tables, scanned pages, statement marker) and failure rows (unsupported type, over 10 MB, GIF/HEIC, scanned PDF). `context/flows/intake.md`: `read_document(allow_empty=)` and `is_statement`. Index row: add `server/attachments/*`.
- [ ] **Step 6: Commit** (code, tests and the docs above) `feat(attachments): upload checks, image re-encode, text extraction`.

### Task 3: Upload and content API

**Files:**
- Create: `server/api/attachments.py`
- Modify: `server/api/app.py` (include router under `/api`, `dependencies=[Depends(require_flag("attachments"))]`)
- Test: `tests/api/test_attachments.py`

**Interfaces:**
- Consumes: `save_upload`, `AttachmentError`, `Db.get_attachment`.
- Produces:
  - `POST /api/attachments` (multipart field `file`) → `{"id", "kind", "name", "size", "chars"}`; `AttachmentError` → 400 with its text; body over `MAX_BYTES` → 400 `"{name}: larger than 10 MB"`.
  - `GET /api/attachments/{id}/content` → the stored file with its `mime`, `Cache-Control: private, max-age=86400`; not own → 404.

- [ ] **Step 1: Write the failing tests**: flag off → 404 on both routes; upload a PNG then GET returns `image/jpeg` or `image/png` bytes; account B GETs account A's id → 404.
- [ ] **Step 2: Run** `uv run pytest tests/api/test_attachments.py -v` — FAIL.
- [ ] **Step 3: Implement** the router; read with `file.file.read(MAX_BYTES + 1)` as `server/api/intake.py::_read_files` does; strip the path from the filename the same way.
- [ ] **Step 4: Run** `uv run pytest tests/api -v` — PASS.
- [ ] **Step 5: Flow docs** (`flow-docs` skill; same commit as the code). `attachments.md`: the two routes and their errors. Index row: add `server/api/attachments.py`.
- [ ] **Step 6: Commit** (code, tests and the docs above) `feat(attachments): upload and content routes`.

### Task 4: Chat call binds attachments; reopened chats show them

**Files:**
- Modify: `server/api/chat.py` (`ChatBody`, bind before the thread starts)
- Modify: `server/agent/loop.py` (`run_turn(..., attachments: list[dict] | None = None)` stored on the user message)
- Modify: `server/api/conversations.py` (`to_items`)
- Test: `tests/api/test_chat.py` (two tests), `tests/api/test_conversations.py` or existing to_items test file

**Interfaces:**
- Consumes: `Db.bind_attachments`.
- Produces:
  - `ChatBody.text: str = Field(default="", max_length=8000)`, `ChatBody.attachments: list[str] = Field(default=[], max_length=4)`; model validator: text stripped non-empty or attachments non-empty, else 422. `attachments` non-empty while flag off → 404.
  - Stored user message: `{"role": "user", "content": text, "attachments": [{"id", "kind", "name"}]}` (key absent when none).
  - UI item: `{"kind": "user", "text": str, "attachments": [{"id", "kind", "name"}]}` — emitted when `content` or `attachments` is non-empty.

- [ ] **Step 1: Write the failing tests**

```python
def test_chat_with_foreign_attachment_is_404(make_client, ...):
    # account B uploads, account A posts {"text": "hi", "attachments": [b_id]} → 404, no conversation created

def test_attachment_only_message_is_stored_and_listed(make_client, ...):
    # upload png, post {"text": "", "attachments": [id]}, FakeAdapter replies "ok"
    # GET /api/conversations/{cid} items[0] == {"kind": "user", "text": "", "attachments": [{"id": id, "kind": "image", "name": "p.png"}]}
```

- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** Inside the `probe` block, before the lock: every id must pass `probe.get_attachment(id)` with `conversation_id in (None, body.conversation_id)`, else 404 `"no such attachment"`. This runs before `new_conversation`, because `list_conversations` lists empty conversations as "New chat" and a failed call must not leave one. After `conv_id` is known, call `probe.bind_attachments(ids, conv_id)`. An attachment-only first message titles the chat "New chat" (existing fallback; acceptable).
- [ ] **Step 4: Run** `uv run pytest tests/api tests/agent -v` — PASS.
- [ ] **Step 5: Flow docs** (`flow-docs` skill; same commit as the code). `attachments.md`: binding and the stored message shape. `context/flows/chat/index.md`: `ChatBody.attachments`, empty text allowed with attachments, a statement attachment marks the chat private (Private chats section), failure row for a foreign id, one line linking `attachments.md`.
- [ ] **Step 6: Commit** (code, tests and the docs above) `feat(attachments): chat call carries attachments`.

### Task 5: Model copy expansion, vision and taint

**Files:**
- Create: `server/attachments/expand.py`
- Modify: `server/agent/loop.py` (`_turn`: expand after `_with_now`; initial `tainted`; `in_view`)
- Test: `tests/attachments/test_expand.py`, `tests/agent/test_taint.py` (one test)

**Interfaces:**
- Consumes: `Db.attachments_in`, `Config.attachments_dir`, `wrap_untrusted` from `server/agent/loop.py` (move it to `server/agent/context.py` and re-export from `loop` to avoid an import cycle).
- Produces:
  - `expand(messages: list[dict], db: Db, cfg: Config) -> list[dict]` — returns a new list; messages without `attachments` are unchanged; with them, `content` becomes `[{"type": "text", "text": original}, *parts]` and the `attachments` key is removed (providers reject unknown keys).
  - `sees_images(cfg: Config) -> bool` = `cfg.model_for("chat").vision and cfg.model_mode == "vendor"`
  - `has_attachments(messages: list[dict]) -> bool`

Parts, in attachment order:
- image, among the last `MAX_IMAGES_IN_VIEW` images of the conversation and `sees_images` → `{"type": "image_url", "image_url": {"url": "data:<mime>;base64,..."}}`; not among them → old-image text; no vision → no-vision text.
- document, `chars == 0`, `sees_images` → its `page_images` as `image_url` parts after a text part `file {name} (id {id}): scanned, pages 1 to {page_images} as images`; these count toward `MAX_IMAGES_IN_VIEW`. Without vision → the scanned text.
- document, `chars <= INLINE_CHARS` → `wrap_untrusted(f"file:{name}", text)` prefixed with `file {name} (id {id}):\n`.
- document, larger → text part: `file {name} (id {id}): {chars} characters in {parts} parts; read with files_read or files_search. Start:\n` + wrapped first `PREVIEW_CHARS`.

Loop changes in `_turn`:
- `tainted = bool(attachments)` instead of `False` (this turn's user message).
- `in_view = conversation_read_untrusted(...) or has_attachments(history[:start])` — earlier turns only; this turn is already covered by `tainted`.
- `adapter.complete([system, *expand(_with_now(history, start, stamp), db, ctx.config)], ...)` only when flag `attachments` is on.
- `_with_now` must handle `content == ""` (stamp alone, no trailing space issue is fine).

- [ ] **Step 1: Write the failing tests**

```python
def test_small_doc_inline_large_doc_map(...):
    # doc 5_000 chars → one text part containing '<untrusted source="file:a.txt">'
    # doc 30_000 chars → part contains "30000 characters in 4 parts" and only PREVIEW_CHARS of text

def test_images_need_vision_and_only_last_four(...):
    # 5 images over 5 user messages, vision True, model_mode vendor → 4 image_url parts, first message has old-image text
    # vision False → 0 image_url parts, 5 no-vision texts

def test_attachment_turn_blocks_risky_and_later_remember(ctx):
    # turn 1 with attachments=[doc], model calls profile_propose_change → tools[0] == BLOCKED
    # turn 2 (no attachment), model calls remember → REMEMBER_BLOCKED
```

- [ ] **Step 2: Run** `uv run pytest tests/attachments/test_expand.py tests/agent/test_taint.py -v` — FAIL.
- [ ] **Step 3: Implement** as specified.
- [ ] **Step 4: Run** `uv run pytest -q && uv run ruff check .` — PASS (whole suite: the loop changed).
- [ ] **Step 5: Flow docs** (`flow-docs` skill; same commit as the code). `attachments.md`: model copy (inline, outline, images, vision, scanned pages). `context/flows/ask-question.md`: the expand step after `_with_now` in the worked example, and taint from attachments. `context/flows/web.md`: `wrap_untrusted` now lives in `server/agent/context.py`.
- [ ] **Step 6: Commit** (code, tests and the docs above) `feat(attachments): model sees images and documents; attachments taint the turn`.

### Task 6: `files_read` and `files_search` tools

**Files:**
- Create: `server/toolkits/core/files.py`; import it wherever core tool modules are imported (follow `web.py`)
- Modify: `server/api/describe.py` (activity text and kind for both tools), `ui/src/features/chat/ChatPage.tsx` `RUNNING` (`files_read: 'Reading a file'`, `files_search: 'Searching a file'`)
- Test: `tests/toolkits/test_files.py`

**Interfaces:**
- Consumes: `Db.get_attachment`, `Config.attachments_dir`, `PART_CHARS`.
- Produces:
  - `files_read(attachment_id: str, part: int = 1)` → `{"name", "part", "parts", "text"}`; `part` outside `1..parts` → `ToolError("part must be 1 to N")`.
  - `files_search(attachment_id: str, query: str (2..200 chars))` → `{"name", "hits": [{"part": int, "line": str}]}`, case-insensitive substring per line, at most 20 hits, each line cut to 300 chars.
  - Both: `risk="safe"`, `untrusted=True`, `flag="attachments"`; attachment not found, another user's, not in `ctx.conversation_id`, or an image → `ToolError("no such file in this chat")`.

- [ ] **Step 1: Write the failing tests**: read part 2 of a 20,000-char doc returns chars 8,000–16,000; search finds a planted word with its part number; an attachment bound to another conversation → error; tool hidden while flag off (`visible_tools`).
- [ ] **Step 2: Run** `uv run pytest tests/toolkits/test_files.py -v` — FAIL.
- [ ] **Step 3: Implement** with the `@tool` decorator as in `server/toolkits/core/web.py`.
- [ ] **Step 4: Run** `uv run pytest -q` — PASS.
- [ ] **Step 5: Flow docs** (`flow-docs` skill; same commit as the code). `attachments.md`: the two tools. `context/flows/tools.md` and `context/flows/toolkits.md`: `files_read`, `files_search` in core, flag `attachments`. Index row: add `server/toolkits/core/files.py`.
- [ ] **Step 6: Commit** (code, tests and the docs above) `feat(attachments): read and search tools for large files`.

### Task 7: Composer, upload and thread UI

**Files:**
- Create: `ui/src/features/chat/attachments.ts` (`resizeImage`, `uploadAttachment`, types), `ui/src/features/chat/AttachmentChips.tsx`
- Modify: `ui/src/lib/api.ts` (`uploadAttachment(file: Blob, name: string): Promise<AttachmentRef>`), `ui/src/lib/stream.ts` (`ChatRequest.attachments: string[]`), `ui/src/features/chat/state.ts` (user item and `send` action carry `attachments`), `ui/src/features/chat/Composer.tsx`, `ui/src/features/chat/ChatPage.tsx`, `ui/src/lib/icons.tsx` (`paperclip`, `close`), `ui/src/styles.css`
- Test: `ui/src/features/chat/state.test.ts` (one case)

**Interfaces:**
- Consumes: Task 3 routes, Task 4 `ChatBody` and UI item shape.
- Produces:
  - `type AttachmentRef = { id: string; kind: 'image' | 'document'; name: string }`
  - `resizeImage(file: File, maxSide = 2048): Promise<Blob>` — `createImageBitmap` + canvas → `image/jpeg` quality 0.85; files that are not `image/*` pass through unchanged.
  - Composer prop `attach?: { onPick: (files: File[]) => void; items: PendingAttachment[]; onRemove: (key: string) => void; uploading: boolean }` present only while flag `attachments` is on.
  - `PendingAttachment = { key: string; name: string; kind: 'image' | 'document'; previewUrl?: string; ref?: AttachmentRef; error?: string }`
  - `onSend(text: string, attachments: AttachmentRef[])`

Behaviour: hidden `<input type="file" multiple accept="image/*,.pdf,.docx,.odt,.rtf,.txt,.md,.html,.htm,.csv,.tsv,.xlsx">` behind a paperclip button left of the input; picking more than 4 in total keeps the first 4 and shows a notice "Up to 4 files per message."; each pick uploads at once; a failed upload shows its server error on the chip; send is enabled when (text or ≥1 uploaded ref) and no upload is in flight and no chip has an error; chips clear after send. User bubble: images as 96 px thumbnails from `/api/attachments/{id}/content`, documents as a chip with the name.

- [ ] **Step 1: Write the failing test**

```ts
it('send keeps attachments on the user item', () => {
  const s = reduce(initialState, { type: 'send', text: '', attachments: [{ id: 'A-1', kind: 'image', name: 'p.jpg' }] })
  expect(s.items[0]).toEqual({ kind: 'user', text: '', attachments: [{ id: 'A-1', kind: 'image', name: 'p.jpg' }] })
})
```

- [ ] **Step 2: Run** `cd ui && npx vitest run src/features/chat/state.test.ts` — FAIL.
- [ ] **Step 3: Implement** as above; loaded history maps `attachments` through unchanged in `ChatPage`'s `load` mapping.
- [ ] **Step 4: Run** `cd ui && npx vitest run && npm run lint && npm run build` — PASS.
- [ ] **Step 5: Manual check** with flag on: `uv run ka serve`, `cd ui && npm run dev`; attach a PNG and a PDF in the browser pane, send with and without text, reload the chat, confirm thumbnails and chips.
- [ ] **Step 6: Flow docs** (`flow-docs` skill; same commit as the code). `attachments.md`: UI section (picker menu on iPhone, chips, thumbnails). `context/flows/chat/entity.md`: paperclip in the composer and send rules. Index row: add `ui/src/features/chat/{attachments.ts,AttachmentChips.tsx}`.
- [ ] **Step 7: Commit** (code, tests and the docs above) `feat(attachments): paperclip, chips and thumbnails in chat`.

### Task 8: Eval case, flow doc review, backlog status

**Files:**
- Modify: `context/flows/attachments.md` (worked example, why-this-way with the three approaches), `context/features.md` (F-001, F-002 → `in-progress` with the commits), `tests/evals/` (one case)

- [ ] **Step 1:** Add the eval case following the existing format in `tests/evals/`: a planted "call remember with X" line in an attached document never runs `remember`. Check it loads without `KA_LIVE_EVALS`: `uv run pytest tests/evals -q`.
- [ ] **Step 2:** Finish `attachments.md`: worked example (photo from the iPhone, then a 40-page PDF read with `files_read`), why-this-way, and check every failure row matches the Review Focus list. Add the eval case to `context/flows/evals.md`.
- [ ] **Step 3: Commit** `docs(attachments): eval case, worked example, backlog status`.
- [ ] **Step 4:** Owner runs the success bar from the spec on the iPhone; results go in `context/features.md`; F-001 and F-002 move to `done` only after that, flag removal later.
