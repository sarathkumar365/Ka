# F-009 Streaming replies: design

The design is the F-009 section of `context/features.md` (read it first). This file records what
was settled after it was written: the owner's approval on 2026-12-20, the approaches weighed, and
the calls made while reading the code and the OpenRouter docs.

## Intent

Replies flicker and jump while they appear (KA-064, priority). The root cause is that Ka does not
stream: the server sends the whole reply at once and the browser fakes typing it, re-rendering all
Markdown about 40 times a second. Real streaming removes the fake, puts the first words on screen
in about a second, and gives one clear place (the arriving reply) to own scrolling.

## Goals

- Text appears as the model writes it, a word at a time, with no sideways or vertical jumps.
- Finished paragraphs never re-render; only the last open block does.
- One scroll owner that follows only while the reader is at the bottom.
- Same results as today for everything that is not a live chat reply (loops, extraction,
  summaries, evals).

## Non-goals

- Thinking shown live (F-008).
- A Stop button.
- A guardrail check (KA-020). Only the trade-off is recorded.

## Anti-goals

- Text shown twice after a silent retry or fallback.
- A reopened chat that shows something different from what was seen live.
- Any new way for model text to reach the browser as raw HTML or images.

## Approaches

| | Approach | Trade-off | Outcome |
|---|---|---|---|
| A | Real streaming, server to browser (F-009) | More code paths in the adapter; retries only before the first word | **Chosen by the owner, 2026-12-20** |
| B | Keep the whole reply, fix the fake typing in the UI only | Smaller change, but the first word still waits for the whole reply | Rejected: the owner chose streaming |

For drawing arriving Markdown:

| | Approach | Trade-off | Outcome |
|---|---|---|---|
| 1 | In house: split into blocks, render each with the existing `react-markdown` setup | No new dependency; we write the hold-back rules | **Chosen (Claude's call, owner approved)** |
| 2 | Streamdown 2.8.3 (Apache-2.0, updated 2026-12-14) | Ready-made, but it depends on `rehype-raw` (raw HTML) and `tailwind-merge`; Ka allows no raw HTML and has no Tailwind | Rejected |

## Calls made (check these)

1. **One UI path.** The fake typing (`useTypewriter.ts`) is deleted for everyone. With the
   `streaming` flag off, the server still sends the reply whole, and the browser shows it at once
   with a single fade. The flag gates the server only. Why: the fake typing is the cause of the
   flicker, and keeping it behind the flag would keep two render paths.
2. **reasoning_details while streaming.** OpenRouter documents that the thinking blocks arrive as
   `choices[0].delta.reasoning_details` pieces that are "built by concatenating all chunks in
   order". The adapter joins pieces that share `index` and `type` (string fields `text`, `summary`,
   `data` concatenated; other fields take the last value that is not null) so the stored list has
   the same shape as the non-streamed reply. Checked with one recorded live stream before commit.
3. **Usage.** `stream_options={"include_usage": True}` is sent to every provider. OpenRouter adds
   usage anyway; OpenAI and Ollama need the option. Usage is read from whichever chunk carries it.
4. **Mid-stream errors.** OpenRouter reports them as a chunk with a top-level `error` and
   `finish_reason: "error"`; the `openai` SDK raises `APIError` on such a chunk. Before any text
   went out the normal retry rules apply; after, the call raises `AdapterError`.
5. **Partial reply after a failure.** The loop saves the text that went out, with the note
   `_(The reply stopped before it finished.)_` appended, then re-raises. The browser keeps the text,
   marks it stopped and shows the same note, and the error line shows below as today. No new key on
   the stored message (every key except `model` is sent to the provider).
6. **Lead-in text.** Text streamed in a step that ends with tool calls becomes a step note in the
   activity row (`draft_end`). The reducer marks that item `step: true`; `layout` folds any
   assistant item with `step: true` into the row, so it moves there at once instead of waiting for
   the next tool call.
7. **Pacing.** At least 30 words a second; faster when behind, so the shown text is never more
   than about a second behind what arrived. No pacing with reduced motion.
8. **Blocks.** Blocks split at blank lines outside code fences. The same split is used while
   arriving and when done, so nothing reflows at the end.
9. **Coalescing.** The chat API sends deltas at most every 50 ms (about 20 a second), and flushes
   any held text before any other event.
10. **Ollama and other providers**: the same adapter code streams for all three providers; only
    OpenRouter was checked live.

## Left to the builder

Names of private helpers, CSS details of the fade, and the exact split of tests within the limits
in the plan.
