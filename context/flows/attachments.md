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

`Db.bind_attachments` ties uploads to the conversation whose message carries them. An id that is missing, another account's, or already in a different conversation fails the whole bind, so a message never half-attaches. Binding a statement marks the chat private, the same rule as a finance tool: amounts are now in the history, so traces carry no content and nightly extraction drops numbers from it. Uploads never sent in a message are deleted after 24 hours (`Db.delete_stale_unbound`).

**Why a reference, not the file, in the stored message.** Stored messages keep `content` as a string. The search index, the time stamp prefix, history trimming, the link check, the chat list and memory extraction all read it as text. Storing provider-format parts with base64 images would break all of them and bloat `ka.db`; uploading to each provider's file store does not work across OpenRouter's fallbacks. So the message stores `attachments: [{id, kind, name}]` and the model copy is built at call time.

## Vision

`ModelConfig.vision` (default false) says the chat model takes images. Images are sent only when it is true and `model_mode` is `vendor`; otherwise the model is told the image is attached but it cannot see it, so it says so instead of guessing.

## Failure cases

| Case | Result |
|---|---|
| Attachment id of another account, or of another chat | the whole bind fails; nothing attached |
| Upload never sent | row and file deleted after 24 hours |
| Bank statement attached | read like any PDF; the chat is marked private |

Interview questions: none yet.
