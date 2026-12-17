# Attachments: upload and storage

Part of [attachments](index.md).

## Storage

Files live in `Config.attachments_dir` (`<data repo>/local/attachments/`), which the data repo git-ignores, so they never reach a commit. One row per file in the `attachments` table (migration 6, `server/store/migrations.py`): owner, conversation (empty until the message is sent), kind (`image` or `document`), name, type, size, stored path, length of the extracted text, how many reading parts it has, how many page images a scanned PDF got, and whether the finance parser recognised it as a bank statement.

Files are linked inside the turn claim (`Db.start_turn`, see [chat](../chat/index.md)): one transaction creates the chat if new, saves the user message and links each upload to that conversation and that message (`attachments.message_id`). An id that is missing, another account's, or already in a different conversation rolls the whole claim back, so a refused call leaves no empty "New chat" and a message never half-attaches. The link is a conditional update (`_link_attachments`), so two chats claiming one upload at once cannot both win; `Db.bind_attachments` is the same link without a message, used to seed tests and evals. Binding a statement marks the chat private, the same rule as a finance tool: amounts are now in the history, so traces carry no content and nightly extraction drops numbers from it. Uploads never sent in a message are deleted after 24 hours (`Db.delete_stale_unbound`).


## Routes (`server/api/attachments.py`, flag `attachments`, 404 while off)

- `POST /api/attachments` takes one file (multipart field `file`) and returns `{id, kind, name, size, chars}`. The composer calls it as soon as a file is picked, so a slow upload overlaps typing; the chat call only carries ids. A refused upload is a 400 with the reason.
- `GET /api/attachments/{id}/content` serves the stored file to its owner only (another account gets 404), with a one-day private cache so thumbnails in a reopened chat load once. An HTML file is sent as a download (`Content-Disposition: attachment`), so an outside page never renders under Ka's own address.

## Upload checks (`server/attachments/ingest.py` `save_upload`)

Everything uploaded is untrusted. Over 10 MB, empty, or a type outside the list is refused with a message for the owner.

- **Images.** The phone already resizes to 2048 px and sends JPEG (iPhone Safari decodes HEIC itself). The server still decodes with Pillow, accepts only JPEG, PNG and WebP, and saves a fresh copy at most 2048 px on the long side. Re-encoding drops EXIF, so GPS never reaches the model or the disk. HEIC and GIF from a desktop are refused: decoding HEIC would need `pillow-heif`, and a GIF is rarely a photo.
- **Documents.** The intake readers do the work in the sandbox (`server/sandbox.py`: child process, 60 s, 1 GB), because a 6 KB PDF can expand to gigabytes. The text is saved as `<id>.txt`; `parts` is its length in 8,000-character pieces for `files_read`.
- **Spreadsheets.** CSV, TSV and XLSX become text (`tables.py` `read_table`): sheet name, columns and row count first, then every row tab-separated, cells cut at 200 characters. A short table goes to the model whole; a long one (a year of bank CSV) goes as an outline showing the header and first rows, and `files_search` / `files_read` reach every later row. Keeping only the first rows was tried first and dropped: the model saw "rows: 300" but could not read rows 51 to 300.
- **Scanned PDFs.** No text layer means empty text. The first 4 pages are rendered to JPEG with pypdfium2 (installed with pdfplumber) as `<id>-p<N>.jpg`, so a model that takes images reads the pages itself. OCR was the alternative: a new engine to install for a case images already cover.
- **Bank statements** are ordinary files. `is_statement` only sets the flag that later marks the chat private.

## Composer (`ui/src/features/chat/attachments.ts`, `AttachmentChips.tsx`)

The paperclip opens a plain `<input type="file" multiple>` with `image/*` and the document types, so iPhone Safari and the home-screen app offer Take Photo, Photo Library and Choose File with no camera permission. On a computer a file can also be dropped anywhere on the chat (a dashed outline shows while dragging) or a screenshot pasted into the box; both go through `filesFrom` into the same pick, and pasted text with no file still types as normal. Neither works while Ka answers, same as the paperclip. Each pick uploads at once (`useAttachments`): photos are first shrunk in the browser to 2048 px JPEG (`resizeImage`, canvas), which also turns HEIC into JPEG because Safari decodes it. Chips show a local `blob:` preview (the CSP allows `img-src blob:` for this), upload state and a remove button; at most 4, more show "Up to 4 files per message." Picks are cleared when the chat changes so a file never posts into another chat (`useClearOnChatChange`), but not when a new chat gets its id from its first answer: files picked while that answer streams belong to it. A sent message shows images as 96 px thumbnails from the content route and documents by name, also after a reload or on another device. The thumbnails load eagerly: with `loading="lazy"` an image above the visible part of the scrolling thread never loaded, because a reopened chat opens at its end (found 17 Dec). A live camera view inside Ka (`getUserMedia`) was rejected: it needs a permission prompt and gives nothing the iOS camera does not.
