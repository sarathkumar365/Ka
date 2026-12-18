# Attachments: failure cases

Part of [attachments](index.md).

| Case | Result |
|---|---|
| Attachment id of another account, or of another chat | the whole turn claim rolls back: no chat, no message, nothing attached |
| More than 4 files picked | first 4 kept, notice in the thread |
| Upload over 10 MB by content-length | 413 before the body is read (`UPLOAD_PATHS` in `server/api/app.py`) |
| Upload never sent | row and file deleted after 24 hours |
| Bank statement attached | read like any PDF; the chat is marked private |
| An image format Ka does not take (ICO, SVG), a renamed non-image, or a damaged PNG | 400 "NAME: unsupported image type"; nothing saved |
| An image that takes over 60 s or 1 GB to decode | the sandbox stops it: 400 "NAME: could not read this image"; the server keeps answering |
| File name with markup or quotes | shown to the model cleaned; the chip shows it as typed |
| Over 10 MB, empty, unknown type | refused with the reason |
| Upload fails on the server (5xx), the connection drops, or the browser cannot read or resize the image | the chip shows "Something went wrong. Try again." or "Connection lost."; a refusal (4xx) shows the server's reason |
| Scanned PDF | first 4 pages kept as images; text length 0 |
| `files_read` on another chat's file or an unsent upload | "no such file in this chat" |
| `files_read` part out of range | "part must be 1 to N" |
| `files_read` on a scanned PDF | "this file has no text (scanned); its pages were sent as images" |
| Same upload sent from two tabs at once | the first chat keeps it; the second gets 404 (conditional update in `_link_attachments`, inside the claim's transaction) |
| Spreadsheet or PDF that breaks the reader | "NAME: could not be read" (the exception type goes to the log); nothing saved |
