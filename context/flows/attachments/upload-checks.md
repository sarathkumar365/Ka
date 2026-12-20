# Attachments: upload checks

Part of the [attachments](index.md) flow; storage and routes are in [upload.md](upload.md).

## Upload checks (`server/attachments/ingest.py` `save_upload`)

Everything uploaded is untrusted. Over 10 MB, empty, or a type outside the list is refused with a message for the owner.

- **Images.** The phone already resizes to 2048 px and sends JPEG (iPhone Safari decodes HEIC itself). The server still decodes every image, in the sandbox like documents (`run_limited`, so a crafted image cannot exhaust or crash the server; 0.3 s against 0.15 s inline for 12 MP), and saves a fresh copy at most 2048 px on the long side. It takes what a phone or computer saves a picture as: JPEG, MPO (a JPEG with extra frames, from portrait and multi-shot photos), PNG, WebP, GIF, BMP, TIFF, AVIF (Pillow) and HEIC/HEIF (`pillow-heif`, for iPhone photos copied to a computer). Multi-frame files keep their first frame. PNG and anything with transparency are stored as PNG (screenshots keep sharp text), everything else as JPEG. Re-encoding drops EXIF, so GPS never reaches the model or the disk. Until 17 Dec only JPEG, PNG and WebP were taken, and phone portrait shots were refused (KA-051).
- **Documents.** The intake readers do the work in the sandbox (`server/sandbox.py`: child process, 60 s, 1 GB), because a 6 KB PDF can expand to gigabytes. The text is saved as `<id>.txt`; `parts` is its length in 8,000-character pieces for `files_read`.
- **Spreadsheets.** CSV, TSV and XLSX become text (`tables.py` `read_table`): sheet name, columns and row count first, then every row tab-separated, cells cut at 200 characters. A short table goes to the model whole; a long one (a year of bank CSV) goes as an outline showing the header and first rows, and `files_search` / `files_read` reach every later row. Keeping only the first rows was tried first and dropped: the model saw "rows: 300" but could not read rows 51 to 300.
- **Scanned PDFs.** No text layer means empty text. The first 4 pages are rendered to JPEG with pypdfium2 (installed with pdfplumber) as `<id>-p<N>.jpg`, so a model that takes images reads the pages itself. OCR was the alternative: a new engine to install for a case images already cover.
- **Bank statements** are ordinary files. `is_statement` only sets the flag that later marks the chat private.
