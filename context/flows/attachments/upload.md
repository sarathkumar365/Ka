# Attachments: upload and storage

Part of [attachments](index.md).

## Storage

Files live in `Config.attachments_dir` (`<data repo>/local/attachments/`), which the data repo git-ignores, so they never reach a commit. One row per file in the `attachments` table (migration 6, `server/store/migrations.py`): owner, conversation (empty until the message is sent), kind (`image` or `document`), name, type, size, stored path, length of the extracted text, how many reading parts it has, how many page images a scanned PDF got, and whether the finance parser recognised it as a bank statement.

Files are linked inside the turn claim (`Db.start_turn`, see [chat](../chat/index.md)): one transaction creates the chat if new, saves the user message and links each upload to that conversation and that message (`attachments.message_id`). An id that is missing, another account's, or already in a different conversation rolls the whole claim back, so a refused call leaves no empty "New chat" and a message never half-attaches. The link is a conditional update (`_link_attachments`), so two chats claiming one upload at once cannot both win; `Db.bind_attachments` is the same link without a message, used to seed tests and evals. Binding a statement marks the chat private, the same rule as a finance tool: amounts are now in the history, so traces carry no content and nightly extraction drops numbers from it. Uploads never sent in a message are deleted after 24 hours (`Db.delete_stale_unbound`).



## Routes (`server/api/attachments.py`)

- `POST /api/attachments` takes one file (multipart field `file`) and returns `{id, kind, name, size, chars}`. The composer calls it as soon as a file is picked, so a slow upload overlaps typing; the chat call only carries ids. A refused upload is a 400 with the reason.
- `GET /api/attachments/{id}/content` serves the stored file to its owner only (another account gets 404), with a one-day private cache so thumbnails in a reopened chat load once. An HTML file is sent as a download (`Content-Disposition: attachment`), so an outside page never renders under Ka's own address.

The checks each file passes (type, size, image and document reading, the table) are in [upload-checks.md](upload-checks.md).
The paperclip, paste, drag and drop and the picked-file chips are in [composer.md](composer.md).
