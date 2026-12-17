# Flow: attachments in chat

**Summary.** The owner attaches photos, screenshots and documents in the chat composer. Each file is uploaded first, checked and stored on this machine, and the chat message only carries its id. Every model call then rebuilds the message with the image or the file's text, so nothing that reads stored messages as text has to change.

Behind flag `attachments` (default off). Design: `docs/superpowers/specs/2026-12-17-attachments-design.md`.

```mermaid
flowchart LR
    P[composer: pick file] --> U[POST /api/attachments]
    U --> S[(attachments table + local/attachments/)]
    P --> C[POST /api/chat attachments: ids]
    C --> B[bind ids to the conversation]
    B --> M[stored user message: text + attachments refs]
    M --> E[model copy: images and text added]
    E --> L[chat model]
```

## Storage

Files live in `Config.attachments_dir` (`<data repo>/local/attachments/`), which the data repo git-ignores, so they never reach a commit. One row per file in the `attachments` table (migration 6, `server/store/migrations.py`): owner, conversation (empty until the message is sent), kind (`image` or `document`), name, type, size, stored path, length of the extracted text, how many reading parts it has, how many page images a scanned PDF got, and whether the finance parser recognised it as a bank statement.

`POST /api/chat` checks every id with `Db.get_attachment` before it creates a conversation, because the chat list shows empty conversations as "New chat" and a refused call must not leave one. `Db.bind_attachments` then ties uploads to the conversation whose message carries them. An id that is missing, another account's, or already in a different conversation fails the whole bind, so a message never half-attaches. Binding a statement marks the chat private, the same rule as a finance tool: amounts are now in the history, so traces carry no content and nightly extraction drops numbers from it. Uploads never sent in a message are deleted after 24 hours (`Db.delete_stale_unbound`).

**Why a reference, not the file, in the stored message.** Stored messages keep `content` as a string. The search index, the time stamp prefix, history trimming, the link check, the chat list and memory extraction all read it as text. Storing provider-format parts with base64 images would break all of them and bloat `ka.db`; uploading to each provider's file store does not work across OpenRouter's fallbacks. So the message stores `attachments: [{id, kind, name}]` and the model copy is built at call time.

## Routes (`server/api/attachments.py`, flag `attachments`, 404 while off)

- `POST /api/attachments` takes one file (multipart field `file`) and returns `{id, kind, name, size, chars}`. The composer calls it as soon as a file is picked, so a slow upload overlaps typing; the chat call only carries ids. A refused upload is a 400 with the reason.
- `GET /api/attachments/{id}/content` serves the stored file to its owner only (another account gets 404), with a one-day private cache so thumbnails in a reopened chat load once.

## Upload checks (`server/attachments/ingest.py` `save_upload`)

Everything uploaded is untrusted. Over 10 MB, empty, or a type outside the list is refused with a message for the owner.

- **Images.** The phone already resizes to 2048 px and sends JPEG (iPhone Safari decodes HEIC itself). The server still decodes with Pillow, accepts only JPEG, PNG and WebP, and saves a fresh copy at most 2048 px on the long side. Re-encoding drops EXIF, so GPS never reaches the model or the disk. HEIC and GIF from a desktop are refused: decoding HEIC would need `pillow-heif`, and a GIF is rarely a photo.
- **Documents.** The intake readers do the work in the sandbox (`server/sandbox.py`: child process, 60 s, 1 GB), because a 6 KB PDF can expand to gigabytes. The text is saved as `<id>.txt`; `parts` is its length in 8,000-character pieces for `files_read`.
- **Spreadsheets.** CSV, TSV and XLSX become a summary (`tables.py` `read_table`): sheet name, columns, row count and the first 50 rows tab-separated. Raw cell dumps waste tokens and hide the shape.
- **Scanned PDFs.** No text layer means empty text. The first 4 pages are rendered to JPEG with pypdfium2 (installed with pdfplumber) as `<id>-p<N>.jpg`, so a model that takes images reads the pages itself. OCR was the alternative: a new engine to install for a case images already cover.
- **Bank statements** are ordinary files. `is_statement` only sets the flag that later marks the chat private.

## Model copy (`server/attachments/expand.py` `expand`)

Each model call rebuilds the user messages that carry attachments as multi-part content and drops the `attachments` key, which providers refuse. It runs whenever references exist, flag on or off, so turning the flag off never breaks an old chat.

- A document up to 12,000 characters goes in whole, inside `<untrusted source="file:NAME">`. A longer one goes in as an outline (size, number of 8,000-character parts, first 1,500 characters) and the model reads on with `files_read` or `files_search`. Sending everything would resend the whole file on every tool step and every later message.
- Images go in as `data:` URLs, read from disk each call. The model remembers nothing between calls, so they are resent each time; only the last 4 images in the chat (photos and scanned pages together) are shown, older ones become a line of text, to cap the cost.
- A missing file becomes "[file NAME is no longer available]" instead of failing the call.

**Taint.** Attached text is outside text, like a web page. A turn whose message brings attachments starts tainted (risky tools blocked), and attachments from earlier turns block `remember`, so a planted line cannot save a memory without the owner's approval.

## Reading long files (`server/toolkits/core/files.py`)

`files_read(attachment_id, part)` returns one 8,000-character part; `files_search(attachment_id, query)` returns up to 20 matching lines (case ignored) with their part number, so the model can jump to the part. Both are safe, untrusted (results wrapped and taint the turn), behind flag `attachments`, and work only on documents bound to the current conversation: another chat's file, an unsent upload or an image answer "no such file in this chat".

## UI (`ui/src/features/chat/attachments.ts`, `AttachmentChips.tsx`)

The paperclip opens a plain `<input type="file" multiple>` with `image/*` and the document types, so iPhone Safari and the home-screen app offer Take Photo, Photo Library and Choose File with no camera permission. Each pick uploads at once (`useAttachments`): photos are first shrunk in the browser to 2048 px JPEG (`resizeImage`, canvas), which also turns HEIC into JPEG because Safari decodes it. Chips show a local `blob:` preview (the CSP allows `img-src blob:` for this), upload state and a remove button; at most 4, more show "Up to 4 files per message." Picks are cleared when the chat changes so a file never posts into another chat. A sent message shows images as 96 px thumbnails from the content route and documents by name, also after a reload. A live camera view inside Ka (`getUserMedia`) was rejected: it needs a permission prompt and gives nothing the iOS camera does not.

## Vision

`ModelConfig.vision` (default false) says the chat model takes images. Images are sent only when it is true and `model_mode` is `vendor`; otherwise the model is told the image is attached but it cannot see it, so it says so instead of guessing.

## Failure cases

| Case | Result |
|---|---|
| Attachment id of another account, or of another chat | the whole bind fails; nothing attached |
| More than 4 files picked | first 4 kept, notice in the thread |
| Upload over 10 MB by content-length | 413 before the body is read (`UPLOAD_PATHS` in `server/api/app.py`) |
| Upload never sent | row and file deleted after 24 hours |
| Bank statement attached | read like any PDF; the chat is marked private |
| GIF, HEIC from a desktop, or a renamed non-image | 400 "NAME: unsupported image type"; nothing saved |
| Over 10 MB, empty, unknown type | refused with the reason |
| Scanned PDF | first 4 pages kept as images; text length 0 |
| `files_read` on another chat's file or an unsent upload | "no such file in this chat" |
| `files_read` part out of range | "part must be 1 to N" |
| Spreadsheet or PDF that breaks the reader | "could not be read (TypeName)"; nothing saved |

Interview questions: none yet.
