# Agent core: streaming

With `run_loop(..., stream=True)`, every model call gets an `on_text` callback, and each piece of answer text leaves as `Event("delta", {"text": piece})` while the model writes it. The adapter still returns the whole `Reply`, so everything after the call (saving, tool calls, the `answer` event) is the same as without streaming. The `answer` event's text is the truth: it replaces whatever the deltas built up in the browser.

## How a step ends

- **No tool calls:** `answer`, as before.
- **Tool calls:** `draft_end` before the first `tool_call`. The text streamed in that step ("Let me check…") was a lead-in, not the answer. It is already saved with the tool calls, and the browser moves it into the turn's activity row.

## Failure after text went out

`_call` collects the pieces it streamed. If the adapter then raises `AdapterError`, the text already shown is saved as the assistant message with `REPLY_STOPPED` (`_(The reply stopped before it finished.)_`) appended, and the error goes up. A reopened chat then shows what was seen live. The final no-tools call (`_final`) does the same: it never adds the canned `stopped` text after shown text.

No retry or fallback happens once text is out; the adapters enforce that (`flows/models/send-back.md`, `adapters/fallback.py`).

## Why this way

- **The whole `Reply` still comes back.** A second, streaming-only path through the loop was the alternative. Keeping one return value means loops, extraction and evals (which never stream) and the chat share every rule after the call.
- **The note is text, not a field.** Every key on a stored message except `model` is sent to the provider, so a `stopped` flag would leak into the next request.

Back to [agent core](index.md).
