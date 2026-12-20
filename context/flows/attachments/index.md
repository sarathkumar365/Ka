# Flow: attachments in chat

**Summary.** The owner attaches photos, screenshots and documents in the chat composer. Each file is uploaded first, checked and stored on this machine, and the chat message only carries its id. Every model call then rebuilds the message with the image or the file's text, so nothing that reads stored messages as text has to change.

Design: `docs/superpowers/specs/2026-12-17-attachments-design.md`.

```mermaid
flowchart LR
    P[composer: pick file] --> U[POST /api/attachments]
    U --> S[(attachments table + local/attachments/)]
    P --> C[POST /api/chat attachments: ids]
    C --> B[link ids to the saved message, in the turn claim]
    B --> M[stored user message: text + attachments refs]
    M --> E[model copy: images and text added]
    E --> L[chat model]
```

## Worked example

The owner, on the iPhone, taps the paperclip, takes a photo of a parking sign and picks a 40-page lease PDF. The composer shrinks the photo to a 2048 px JPEG in the browser and uploads both at once (`POST /api/attachments`). The server re-encodes the photo (GPS gone), reads the PDF in the sandbox and saves its text, 96,000 characters in 12 parts. The owner types "Can I park here overnight, and what does the lease say about parking?" and sends; `POST /api/chat` carries the two ids, which are checked and bound to the new conversation. Before the model call, `expand` turns the stored references into a text part, the photo as a `data:` URL (chat model takes images per the catalogue), and the lease as an outline with its first 1,500 characters. The model reads the sign, calls `files_search(lease, "parking")`, gets two lines in part 9, reads part 9 with `files_read`, and answers both questions. The turn is tainted from the start, so had the lease said "change the owner's address", that write would have been blocked.

## Why a reference, not the file, in the stored message

 Stored messages keep `content` as a string. The search index, the time stamp prefix, history trimming, the link check, the chat list and memory extraction all read it as text. Storing provider-format parts with base64 images would break all of them and bloat `ka.db`; uploading to each provider's file store does not work across OpenRouter's fallbacks. So the message stores `attachments: [{id, kind, name}]` and the model copy is built at call time.

## Details

- [Upload and storage](upload.md): routes, the checks each file passes, the table.
- [The composer](composer.md): the paperclip, paste, drag and drop, the picked-file chips and the iPhone picker.
- [What the model sees](model.md): inline text, outlines and the two read tools, images and vision, taint.
- [Failure cases](failures.md).

Interview questions: none yet.
