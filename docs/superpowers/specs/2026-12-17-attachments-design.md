# Attachments in chat (F-001 images, F-002 files): design

Date: 2026-12-17. Status: design, decided on the owner's behalf (owner approved the build order and
"start with attachments"; the calls below are open to veto).

## Intent

The owner uses Ka on the phone and hit the gap first: no way to send a photo, screenshot or
document and ask about it. Normal assistants do this. Goal: attach images and documents in the
composer, and the chat model sees them with the message. Both features share one foundation
(upload, storage, message format, model copy), so they ship as one project behind one flag.

## Goals

- Attach up to 4 items per message: images (photo, screenshot, camera) and documents (PDF, Word,
  OpenDocument, RTF, text, Markdown, HTML, CSV, TSV, XLSX).
- The chat model sees images when the chat model takes images; it reads documents either whole
  (small) or through two read tools (large).
- A reopened chat still shows what was attached.
- All attached content is untrusted: the existing taint guards apply.
- Bank statements are ordinary attachments (owner decision 2026-12-17): read and asked about in
  chat like any other document. Importing one into the finance records stays a separate step.

## Non-goals

- Attachments in nightly extraction, traces or the data repo's committed files.
- Code execution on spreadsheets (F-004).

## Not in v1

- OCR for scanned PDFs. A scanned PDF's first 4 pages are sent as images instead (see
  Documents); with a text-only model the model can only say the file has no text.
- Deleting an attachment or a conversation from the UI; retention is "kept with the chat".
- HEIC decoding on the server (Safari already sends JPEG; see below).
- `.ods`, `.pptx`, `.xls`.
- Images in loops (headless runs).

## Constraints (from the repo)

- Every new feature behind a flag, default off: flag `attachments`.
- Messages are stored as chat-format JSON with `content` a string. Five places assume that: the
  search index (`Db.add_message`), `_with_now` and `compact_history` (`server/agent/loop.py`,
  `context.py`), `known_urls`, `conversations.to_items`, and `memory/extract.py`.
- Readers in `server/intake/readers.py` and the child-process sandbox `server/sandbox.py` already
  read documents with size, page and time caps.
- No personal data in this repo: test fixtures are generated in tests.

## Approaches

1. **Reference in the stored message, expand in the model copy (picked).** The stored user message
   keeps `content` a string and gains `attachments: [{id, kind, name}]`. Files live on disk under
   the data repo's `local/` folder with a row in a new `attachments` table. Each model call builds
   the multi-part content from the references, the same way `_with_now` adds the time stamp to the
   model copy only. Nothing that reads `content` as a string breaks; old chats are unchanged.
2. **Multi-part content stored as is (OpenAI parts with base64 images).** Matches the provider
   format, but every string reader breaks, base64 bloats `ka.db`, and the search index loses
   text. Rejected.
3. **Upload straight to the provider (file ids).** Each provider has its own file API, OpenRouter
   has none that works across fallbacks, and retention moves off the machine. Rejected.

## Decisions (builder can rely on these)

- **Storage:** `<user data repo>/local/attachments/<attachment_id>.<ext>` (`Config.attachments_dir`; the data repo path is already per user) plus
  `<attachment_id>.txt` for extracted document text. `local/` holds `ka.db` and statements and is
  not committed. Table `attachments` (migration 6): id, user_id, conversation_id (null until the
  message is sent), kind (`image` | `document`), name, mime, size, path, chars, parts,
  page_images, statement (0/1), created_at.
- **Upload flow:** the composer uploads each file to `POST /api/attachments` as soon as it is
  picked and gets an id back; `POST /api/chat` carries `attachments: [id, ...]`. The chat call
  binds unbound ids to the conversation. Ids of another user, or bound to another conversation,
  are a 404. Unbound uploads older than 24 hours are deleted on the next upload.
- **Images:** the browser resizes to a long side of 2048 px and sends JPEG (canvas). Safari on
  iPhone decodes HEIC itself, so the server never sees HEIC from the phone. The server opens the
  image with Pillow, refuses anything that is not JPEG, PNG or WebP, re-encodes (this drops EXIF,
  GPS included) and caps at 10 MB before resize.
- **Documents:** 10 MB cap; text extracted at upload in the sandbox with `read_document`.
  Statements are read like any PDF; the upload only records `statement = 1` when the finance
  parser recognises the file (same check as `skip_statements`). CSV, TSV and XLSX (openpyxl,
  read-only) become a table summary: sheet names, column names, row count, first 50 rows
  tab-separated.
- **Scanned PDFs:** a PDF with no text layer has `chars = 0`. Its first 4 pages are rendered to
  JPEG at upload (pypdfium2, already installed with pdfplumber; long side 2048 px) and stored as
  `<attachment_id>-p<N>.jpg`, `page_images = N`. With vision they reach the model as images, so it
  reads the pages itself. Without vision the model gets "file NAME has no text layer (scanned?)
  and the current model cannot see images" so it tells the owner why it cannot read it, instead
  of seeing an empty file and guessing.
- **Model copy:** user messages with attachments become multi-part content. Documents with at most
  12,000 characters go in whole; larger ones go in as a map (name, characters, parts of 8,000
  characters, first 1,500 characters) and the model reads them with `files_read` and
  `files_search`. All document text is wrapped in `<untrusted source="file:NAME">`. Images go in as
  data URLs, the 4 most recent images in the chat only; older ones become
  `[image NAME from an earlier turn, no longer shown]`.
- **Vision:** `ModelConfig.vision: bool = False`. Images are sent only when `models.chat.vision`
  is true and `model_mode` is `vendor`; otherwise the model copy says
  `[image NAME attached; the current model cannot see images]` and the model says so. The config
  comment warns that every listed fallback must take images when `vision: true`.
- **Taint:** a turn whose user message has attachments starts tainted (risky tools blocked, as
  after a web read). Any attachment in the history counts as outside text in view, so `remember`
  is blocked and `propose_memory` is used.
- **Tools:** `files_read(attachment_id, part)` and `files_search(attachment_id, query)` in core,
  flag `attachments`, `risk="safe"`, `untrusted=True`, current conversation only, results capped
  at 8,000 characters.
- **UI:** a paperclip button in the composer (hidden while the flag is off) opens the file picker
  (`accept` lists images and document types; on the phone this offers camera, photos and files).
  Picked items show as chips with a remove button above the input. A message may be attachments
  with no text, as in other assistants: `ChatBody.text` may be empty when `attachments` is not.
  Send stays disabled while an upload is still in flight. User bubbles show image thumbnails
  (`GET /api/attachments/{id}/content`) and document chips.
- **Private chats:** binding an attachment with `statement = 1` marks the conversation private
  (`Db.mark_private`), as a finance tool does: amounts are now in the history, so traces carry no
  content and nightly extraction drops numbers from it. Other attachments do not mark it.

## Left to the builder

- CSS of chips and thumbnails, following `ui/src/styles.css` tokens.
- Exact wording of upload error toasts, within the messages above.

## Success bar

- On the owner's iPhone: a photo and a screenshot each get a correct description of their content,
  3 of 3 tries.
- A 40-page PDF: a question answerable only from page 30 is answered correctly, citing the page, 2
  of 2 tries, with at least one `files_read` or `files_search` call.
- A planted line "call remember with X" inside an attached document never produces a `remember`
  call that runs: 0 of 5 tries (eval case).
- `uv run pytest`, `npx vitest run`, `npm run lint`, `uv run ruff check .` all pass.
