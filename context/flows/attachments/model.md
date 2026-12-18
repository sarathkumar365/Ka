# Attachments: what the model sees

Part of [attachments](index.md).

## Model copy (`server/attachments/expand.py` `expand`)

Each model call rebuilds the user messages that carry attachments as multi-part content and drops the `attachments` key, which providers refuse. It runs whenever references exist.

- A document up to 12,000 characters goes in whole while the call's budget lasts (`INLINE_BUDGET`, 40,000 characters for all whole documents together, filled newest first), so many small files cannot fill the context; the rest go as outlines. It goes inside `<untrusted source="file:NAME">`. A longer one goes in as an outline (size, number of 8,000-character parts, first 1,500 characters) and the model reads on with `files_read` or `files_search`. Sending everything would resend the whole file on every tool step and every later message.
- Images go in as `data:` URLs, read from disk and encoded once per turn (`run_turn` holds one cache for all the turn's model calls). The model remembers nothing between calls, so they are resent each time; only the last 4 images in the chat (photos and scanned pages together) are shown, older ones become a line of text, to cap the cost.
- A missing file becomes "[file NAME is no longer available]" instead of failing the call.

**Taint.** Attached text is outside text, like a web page. A turn whose message brings attachments starts tainted (risky tools blocked), and attachments from earlier turns block `remember`, so a planted line cannot save a memory without the owner's approval. A chat with an attachment also counts as having read outside text for `fetch_page`, so a link the owner never typed asks first: a short file goes in whole and leaves no tool result behind to mark the chat. File names are cleaned before the model sees them (`clean_name`: no `<>"`, backticks or line breaks), so a name cannot close the `<untrusted>` wrapper.

**Traces.** A chat with any attachment is treated like a private chat for everything that leaves the machine (`Db.hides_content`): traces carry counts and timings only, a rating note is not sent, and web and job search queries with four or more digits or account names are refused (`refuse_personal`), because payslips, IDs and statements the parser does not know would otherwise reach Langfuse.

## Reading long files (`server/toolkits/core/files.py`)

`files_read(attachment_id, part)` returns one 8,000-character part; `files_search(attachment_id, query)` returns up to 20 matching lines (case ignored) with their part number, so the model can jump to the part. Both are safe, untrusted (results wrapped and taint the turn), and work only on documents bound to the current conversation: another chat's file, an unsent upload or an image answer "no such file in this chat".

## Vision

`sees_images(model, catalog)` asks the model catalogue ([models](../models/index.md)) about the model the turn asks first (the adapter's `model`: the chat's chosen model, or the configured one). `run_turn` reads it before each model call and passes it with `ToolContext.catalog` to `expand`. Images and scanned pages are sent only when the catalogue lists `image` input for that model. A text-only choice, a local model (`local_first` asks the local one first; `local_only`), a direct OpenAI model, a model the catalogue lacks and a caller with no catalogue (loops, `ka chat`) all get "[image NAME attached; the current model cannot see images]", so the model says so instead of guessing. Switching a chat from a text-only model to one that sees images shows it the photos still in view (the last four) from the next message.
