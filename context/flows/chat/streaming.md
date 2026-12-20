# Chat: a streaming reply in the browser

With flag `streaming`, the server sends the reply as `delta` frames while the model writes it ([server half](index.md), [agent core: streaming](../agent-core/streaming.md)). This page covers how the browser draws it without the flicker of KA-064.

## One arriving item

`state.ts` `reduce` keeps the reply as one assistant item with `status: 'arriving' | 'done' | 'stopped'`. That status is the only source of truth for whether Ka is still writing.

- `delta` appends to the arriving item (or makes it), with phase `answering`.
- `answer` replaces the item's text with the final text and sets `done`.
- `draft_end` marks the item `step: true`. `layout` (`activity.ts`) then folds it into the turn's activity row at once, so a "Let me check…" lead-in moves out of the answer's place.
- `error` while arriving keeps the text, appends `S.replyStopped` (the same note the server saves) and sets `stopped`. A reopened chat reads the note at the end of the saved text and shows the same thing.

With the flag off the `answer` arrives whole and shows at once. The fake typing (`useTypewriter.ts`) is gone for everyone.

## Drawing it

- **Words, not letters.** `usePacedText` shows whole words on animation frames, at least 30 words a second and faster when behind, so it never trails the model by more than about a second. A last word with nothing after it waits for the next piece, so a word never grows letter by letter or hops lines. Replies that did not stream here, and everyone with reduced motion, get the whole text. Pacing runs up to about a second behind the model, so the reply counts as arriving (held-back Markdown, `aria-busy`) until the last word is shown, not only until the `answer` event. Rows are keyed by a load counter (`epoch`) as well as their place, so opening another chat never reuses a reply's pacing from the last one.
- **Blocks rendered once.** `Markdown.tsx` splits the text at blank lines outside code fences (`splitBlocks` in `blocks.ts`) and renders each block through a memoised `Block`. Only the last block re-renders while text arrives. The split is the same when done, so nothing reflows at the end.
- **Half-written Markdown held back.** `settle` closes an unfinished `**`, `*` or `` ` ``, shows an unfinished link as its words, and draws an open code block or table as plain text (`.md-plain`) until it closes.
- **No moving layout.** A reply row only fades in (`.fade`, opacity only); other new rows keep the height reveal. Replies do not use `text-wrap: pretty`: Safari re-balances whole paragraphs with it, so turning it on at the end moved every line once more (final review, 20 Dec). A closed code block has its copy bar from the moment it closes, so no bar appears at the end. Copy and feedback for the whole reply show only when `done`.
- **One scroll owner.** `createFollower` (`follow.ts`) makes every scroll write: instant, at most once per animation frame, only while the reader is at the end, asked for by a ResizeObserver on the thread and the scroller. Three writers used to fight (a smooth scroll per change, an instant one on growth, one more after each row opened), which shook the text while a reply arrived.
- **A turn that ends early.** If the turn stops or fails while a reply arrives, the text shown so far stays, marked stopped with the same note the server saves (also when the last step streams text and then still asks for tools).
- **Screen readers.** The reply has `aria-busy` while it arrives and no live region; the hidden status line says `S.replied` once.

## Why this way

Streamdown (Vercel) does the same block memoising and Markdown completion, but it depends on raw HTML support and Tailwind, which Ka does not allow or use. The in-house version uses the `react-markdown` setup Ka already had, with its safety rules (no raw HTML, no images, links in a new tab).

Back to [chat](index.md).
