# F-009 Streaming Replies Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chat replies stream from the model to the browser and appear word by word without flicker (fixes KA-064 at the root).

**Architecture:** The adapter protocol gains an optional `on_text` callback. With it, `OpenAICompatAdapter` streams, calls back with each text piece, and still returns the whole `Reply`. Every wrapper passes it through. The core loop turns pieces into `delta` events and ends a tool step with `draft_end`. The chat API sends them as server-sent events, coalesced. In the browser, the reducer keeps one arriving assistant item. A word-pacing hook and a block-split Markdown renderer draw it, and one scroll controller owns all scroll writes.

**Tech Stack:** Python 3, FastAPI, `openai` SDK, pytest. React 19, Vite, Vitest, `react-markdown` + `remark-gfm`.

**Spec:** `context/features.md` section F-009 (the design), plus `docs/superpowers/specs/2026-12-20-streaming-replies-design.md` (approaches and the 10 calls made since). Read both.

## Global Constraints

- Flag `streaming` in `server/flags.py` and `config.example.yaml`, default off. It gates the server only; the browser has one path (design call 1).
- Callers that pass no `on_text` behave exactly as today: loops, extraction, summaries, evals, CLI chat.
- After any text went to `on_text`: no retry, no `reasoning_effort` re-try, no `reasoning_details` strip-and-retry, no fallback switch. The call raises `AdapterError`.
- `finish_reason == "length"` still raises `AdapterError` with the existing message.
- Stored `reasoning_details` keep the non-streamed shape (design call 2). Never shown, never traced.
- Partial reply note, server and browser, exact text: `_(The reply stopped before it finished.)_`. Browser copy lives in `ui/src/lib/strings.ts` as `S.replyStopped`.
- No raw HTML, no images, links `target="_blank" rel="noreferrer noopener"` (unchanged `Markdown.tsx` rules).
- Deltas leave the chat API at most once per 50 ms. Held text is flushed before any other event.
- Pacing: at least 30 words a second; never more than about 1 s behind. No pacing with `prefers-reduced-motion: reduce`.
- No `aria-live` on the growing reply. `aria-busy="true"` while it arrives.
- All front-end strings in `ui/src/lib/strings.ts`. No new npm dependency.
- AGENTS.md: list files and callers before editing; flow docs in the same commit as the flow change (`flow-docs` skill); few tests, one per risky behaviour; tracker status `fixed` with the commit hash in the same commit.
- Test only on a throwaway copy on another port. Never touch live data or :8000.

## Review Focus

1. A tool call whose `id` and `name` arrive in the first chunk and `arguments` across many chunks, with two tool calls interleaved by `index`. Expect the same `ToolCall` list as the non-streamed call. Pinned in Task 1.
2. A provider error after some text went out. Expect one `AdapterError`, no second request, the partial text saved with the note, and the browser keeping the text marked stopped. Pinned in Tasks 1, 3 and 5.
3. A local-first fallback where the primary streams text and then fails. Expect no switch to the backup. Pinned in Task 2.
4. A reply ending inside an open code fence or with an unclosed `**`. Expect plain text for the fence and closed emphasis, no layout flip when the closer arrives. Pinned in Task 6.
5. A reader who scrolled up while a reply arrives. Expect no snap back down until they scroll back to the bottom. Pinned in Task 7.

---

### Task 1: Adapter protocol and streaming in `OpenAICompatAdapter`

**Files:**
- Modify: `server/agent/core/types.py` (`Adapter.complete`)
- Modify: `server/agent/adapters/openai_compat.py` (`complete`, new private stream reader)
- Modify: `server/agent/adapters/fake.py` (`FakeAdapter`)
- Test: `tests/agent/adapters/test_openai_compat.py`

**Interfaces:**
- Produces: `Adapter.complete(self, messages: list[dict], tools: list[dict], tool_choice: str | None = None, on_text: Callable[[str], None] | None = None) -> Reply`. With `on_text`, the adapter streams and calls `on_text(piece)` for each non-empty content piece, in order. It returns the same whole `Reply`.
- Produces: `FakeAdapter(replies, chunk: int | None = None)`. With `on_text` set and `chunk` set, it calls `on_text` with `reply.text` in slices of `chunk` characters before returning. A scripted `AdapterError` in `replies` is raised (after streaming `partial` text, see below).
- Produces: `FakeAdapter` accepts a script item `Partial(text: str, error: AdapterError)` (new dataclass in `fake.py`): streams `text` to `on_text`, then raises `error`.

- [ ] **Step 1: Write the failing tests** in `tests/agent/adapters/test_openai_compat.py`. Add a `chunk(content=None, tool_calls=None, finish=None, usage=None, model="m", details=None)` helper building `NS(choices=[NS(delta=NS(content=..., tool_calls=..., reasoning_details=details), finish_reason=finish)], usage=..., model=model)` and an iterator class `FakeStream(chunks, fail_after=None)` that raises `openai.APIError` after `fail_after` chunks. `FakeClient._create` returns the script item as is, so a `FakeStream` is returned for `stream=True`.

```python
def test_stream_assembles_same_reply_as_whole_call():
    pieces = []
    tc = lambda i, id=None, name=None, args=None: NS(index=i, id=id, function=NS(name=name, arguments=args))
    stream = FakeStream([
        chunk(content="Let me "), chunk(content="check."),
        chunk(tool_calls=[tc(0, "c1", "search", '{"q":'), tc(1, "c2", "read", "")]),
        chunk(tool_calls=[tc(1, args='{"url":"u"}'), tc(0, args='"x"}')]),
        chunk(finish="tool_calls"),
        chunk(usage=NS(prompt_tokens=7, completion_tokens=5)),
    ])
    a = adapter([stream], [])
    reply = a.complete([], [{"type": "function"}], on_text=pieces.append)
    assert pieces == ["Let me ", "check."]
    assert reply.text == "Let me check."
    assert [(c.id, c.name, c.arguments) for c in reply.tool_calls] == [
        ("c1", "search", '{"q":"x"}'), ("c2", "read", '{"url":"u"}')]
    assert reply.usage.prompt_tokens == 7 and reply.usage.completion_tokens == 5
    assert a.client.last["stream"] is True
    assert a.client.last["stream_options"] == {"include_usage": True}


def test_stream_joins_reasoning_pieces_by_index():
    d = lambda **kw: {"type": "reasoning.text", "index": 0, **kw}
    stream = FakeStream([
        chunk(details=[d(text="Think", signature=None)]),
        chunk(details=[d(text="ing", signature="sig")]),
        chunk(content="ok", finish="stop"),
    ])
    reply = adapter([stream], []).complete([], [], on_text=lambda t: None)
    assert reply.reasoning_details == [{"type": "reasoning.text", "index": 0, "text": "Thinking", "signature": "sig"}]


def test_stream_error_after_text_raises_without_retry():
    stream = FakeStream([chunk(content="Half")], fail_after=1)
    a = adapter([stream, good()], [])
    with pytest.raises(AdapterError):
        a.complete([], [], on_text=lambda t: None)
    assert a.client.calls == 1


def test_stream_retries_rate_limit_before_any_text():
    a = adapter([rate_limit(), FakeStream([chunk(content="hi", finish="stop")])], [])
    assert a.complete([], [], on_text=lambda t: None).text == "hi"


def test_stream_cut_off_at_limit_still_raises():
    stream = FakeStream([chunk(content="Half"), chunk(finish="length")])
    with pytest.raises(AdapterError, match="cut off"):
        adapter([stream], []).complete([], [], on_text=lambda t: None)
```

The second test's expected dict has no `id` key because none was sent. `FakeStream` raises `openai.APIError("upstream", request=REQ, body=None)`.

- [ ] **Step 2: Run them, expect FAIL**

Run: `uv run pytest tests/agent/adapters/test_openai_compat.py -q -k stream`
Expected: 5 failed (`complete() got an unexpected keyword argument 'on_text'`).

- [ ] **Step 3: Implement.**
  - `types.py`: add `on_text` to the protocol and a one-line comment: with it the adapter streams and still returns the whole reply.
  - `openai_compat.py`:
    - Move the request-and-retry loop into `_create(self, kwargs: dict, sent: Callable[[], bool]) -> resp`. `sent()` true means text went out, so the next failure raises `AdapterError("model stream failed after text was shown")` with no retry.
    - Add `_read_stream(self, stream, on_text) -> tuple[str | None, list[ToolCall], Usage, str, list | None, str | None]` returning text, calls, usage, answering model, joined details and finish reason.
    - Tool calls are keyed by `index`: the first non-null `id` and `name` win, and `arguments` concatenate. Each call to `on_text` gets the content piece.
    - Read `finish_reason` from any chunk that has one. Read usage from any chunk with a `usage` attribute that is not None. Read `model` from the first chunk that has one.
    - Pass details through `_join_details(pieces: list[dict]) -> list[dict] | None`, which joins by `(index, type)` as design call 2 says, keeping first-seen order.
    - Both stream iteration and `create` are inside the same `try`, so a mid-stream `openai.APIError` goes through the same error handling. It is retryable only while nothing was sent.
    - `complete` with `on_text`: set `kwargs["stream"] = True` and `kwargs["stream_options"] = {"include_usage": True}`. Use the reader, then the existing length check, `_usage`, and `_requested_id`.
    - Without `on_text` the code path is unchanged.
    - Before writing, check the field names against https://openrouter.ai/docs/api-reference/streaming and the `openai` SDK `ChatCompletionChunk` type installed in `.venv`. Record any difference as a ledger ruling.
  - `fake.py`: add `chunk` and `Partial` as in the Interfaces block.

- [ ] **Step 4: Run, expect PASS**

Run: `uv run pytest tests/agent/adapters -q`
Expected: all pass, including the existing non-stream tests.

- [ ] **Step 5: Commit**

```bash
git add server/agent/core/types.py server/agent/adapters/openai_compat.py server/agent/adapters/fake.py tests/agent/adapters/test_openai_compat.py
git commit -m "feat(adapter): stream a reply to on_text and still return the whole Reply (F-009)"
```

### Task 2: Wrappers pass `on_text` through

**Files:**
- Modify: `server/usage.py` (`DailyLimitAdapter.complete`)
- Modify: `server/tracing.py` (`TracedAdapter.complete`)
- Modify: `server/loops/runner.py` (`BudgetAdapter.complete`)
- Modify: `server/agent/adapters/fallback.py` (`FallbackAdapter.complete`)
- Test: `tests/agent/adapters/test_fallback.py`

**Interfaces:**
- Consumes: `Adapter.complete(..., on_text=None)` and `FakeAdapter`/`Partial` from Task 1.
- Produces: every wrapper `complete(messages, tools, tool_choice=None, on_text=None)`. It forwards `on_text` only when it is not None (`self.inner.complete(messages, tools, tool_choice, on_text=on_text)` vs the old 3-argument call), so inner test doubles without the parameter keep working.

- [ ] **Step 1: Write the failing test** in `tests/agent/adapters/test_fallback.py`:

```python
def test_no_switch_to_backup_after_text_went_out():
    primary = FakeAdapter([Partial("Hal", AdapterError("dropped"))])
    backup = FakeAdapter([Reply(text="backup")])
    reasons = []
    shown = []
    with pytest.raises(AdapterError):
        FallbackAdapter(primary, backup, reasons.append).complete([], [], on_text=shown.append)
    assert shown == ["Hal"] and backup.calls == [] and reasons == []
```

- [ ] **Step 2: Run, expect FAIL**

Run: `uv run pytest tests/agent/adapters/test_fallback.py -q`
Expected: FAIL (`unexpected keyword argument 'on_text'`).

- [ ] **Step 3: Implement.** `FallbackAdapter` wraps `on_text` in a local recorder that sets `sent = True`. On an error or an empty reply with `sent` true, it re-raises the error, or raises `AdapterError("local model stopped after text was shown")` for an empty reply. It never calls the backup in that case. `TracedAdapter` still records the whole reply at the end. `BudgetAdapter` checks before and charges after, as today.

- [ ] **Step 4: Run, expect PASS**

Run: `uv run pytest tests/agent/adapters tests/test_tracing.py tests/loops -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/usage.py server/tracing.py server/loops/runner.py server/agent/adapters/fallback.py tests/agent/adapters/test_fallback.py
git commit -m "feat(adapter): wrappers pass on_text through; fallback never switches after text went out (F-009)"
```

### Task 3: Core loop emits `delta` and `draft_end`; partial reply saved

**Files:**
- Modify: `server/agent/core/loop.py` (`Event`, `run_loop`, `_final`)
- Modify: `server/agent/core/__init__.py` (export `REPLY_STOPPED`)
- Modify: `server/agent/turn.py` (`run_turn` gains `stream`)
- Modify: `context/flows/agent-core/index.md`, `context/flows/agent-core/harness.md` (event list, streaming, partial save)
- Test: `tests/agent/core/test_core_loop.py`

**Interfaces:**
- Consumes: `FakeAdapter(replies, chunk=...)`, `Partial` (Task 1).
- Produces: `Event.kind` adds `"delta"` (`data={"text": str}`) and `"draft_end"` (`data={}`).
- Produces: `run_loop(..., stream: bool = False)`. With `stream=True`, each `adapter.complete` call gets `on_text=lambda t: on_event(Event("delta", {"text": t}))`.
- Produces: `REPLY_STOPPED = "_(The reply stopped before it finished.)_"` in `loop.py`.
- Produces: `run_turn(..., stream: bool = False)`, passed to `run_loop`.

- [ ] **Step 1: Write the failing tests** in `tests/agent/core/test_core_loop.py`, using the file's existing session double:

```python
def test_stream_deltas_join_to_answer():
    events = []
    adapter = FakeAdapter([Reply(text="Hello there, friend.")], chunk=4)
    run_loop(session(), adapter, approve=lambda p: True, on_event=events.append, stream=True)
    deltas = "".join(e.data["text"] for e in events if e.kind == "delta")
    answer = next(e for e in events if e.kind == "answer")
    assert deltas == answer.data["text"] == "Hello there, friend."


def test_stream_tool_step_ends_with_draft_end():
    events = []
    first = Reply(text="Let me check.", tool_calls=[ToolCall("c1", "lookup", "{}")])
    adapter = FakeAdapter([first, Reply(text="Done.")], chunk=5)
    run_loop(session(), adapter, approve=lambda p: True, on_event=events.append, stream=True)
    kinds = [e.kind for e in events]
    assert kinds.index("draft_end") < kinds.index("tool_call")


def test_stream_failure_saves_partial_with_note_and_raises():
    s = session()
    adapter = FakeAdapter([Partial("Half a", AdapterError("dropped"))])
    with pytest.raises(AdapterError):
        run_loop(s, adapter, approve=lambda p: True, stream=True)
    assert s.saved[-1] == {"role": "assistant", "content": "Half a\n\n" + REPLY_STOPPED, "model": ""}
```

Adapt the names `session()`, `s.saved` and the `lookup` tool to the doubles that file already has.

- [ ] **Step 2: Run, expect FAIL**

Run: `uv run pytest tests/agent/core/test_core_loop.py -q -k stream`
Expected: 3 failed (`unexpected keyword argument 'stream'`).

- [ ] **Step 3: Implement.**
  - `run_loop` and `_final` call through one helper, `_call(adapter, messages, specs, tool_choice, on_event, stream) -> Reply`.
    - The helper collects streamed pieces.
    - On `AdapterError` with collected text: save `{"role": "assistant", "content": text + "\n\n" + REPLY_STOPPED, "model": getattr(adapter, "model", "")}` via `session.save`, then re-raise.
    - Without `stream`, it is the old call, unchanged.
  - After a step with tool calls and any streamed text, emit `Event("draft_end")` before the first `tool_call` event.
  - `_final` keeps its `except AdapterError: reply = Reply()`. When text was streamed, though, the partial save and re-raise above happen first, so the canned stopped text never follows shown text.
  - Update `context/flows/agent-core/index.md` and `harness.md` with the `flow-docs` skill: the two new events, `stream` on `run_loop`/`run_turn`, and the partial-save rule.

- [ ] **Step 4: Run, expect PASS**

Run: `uv run pytest tests/agent -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/agent/core server/agent/turn.py tests/agent/core/test_core_loop.py context/flows/agent-core
git commit -m "feat(core): stream deltas, end a tool step with draft_end, save a partial reply with a note (F-009)"
```

### Task 4: Flag and chat API

**Files:**
- Modify: `server/flags.py` (`"streaming": FlagInfo("Replies stream as the model writes them (F-009)")`)
- Modify: `config.example.yaml` (`streaming: false`)
- Modify: `server/api/chat.py` (`work`, `on_event`)
- Modify: `context/flows/flags.md` (seven flags; the new row), `context/flows/chat/index.md` (replace "Answer arrives whole" with the server half of streaming), `context/decisions.md` (guardrail trade-off, F-009 item 7, and design call 1)
- Test: `tests/api/test_chat.py`

**Interfaces:**
- Consumes: `run_turn(..., stream=...)`, `Event` kinds `delta`/`draft_end` (Task 3).
- Produces: SSE events `delta` (`{"text": str}`, joined) and `draft_end` (`{}`), in order with the others.
- Produces: `DELTA_EVERY = 0.05` (seconds) in `chat.py`.

- [ ] **Step 1: Write the failing test** in `tests/api/test_chat.py`, using its existing app fixture and fake adapter factory. Turn the flag on in the test config, script `FakeAdapter([Reply(text="one two three four five six")], chunk=2)`, post a chat, and parse the frames:

```python
def test_streaming_flag_sends_joined_deltas_before_answer(...):
    names, deltas = ..., ...  # parsed from the SSE body
    assert "".join(deltas) == "one two three four five six"
    assert len(deltas) < 13  # 13 pieces were sent; coalescing joined some
    assert names.index("answer") > max(i for i, n in enumerate(names) if n == "delta")
```

Use a fake clock (`monkeypatch.setattr(chat, "monotonic", ...)`, advancing 0.01 per call) so coalescing is deterministic. With the flag off, the same script sends no `delta` (one assertion in the same test).

- [ ] **Step 2: Run, expect FAIL**

Run: `uv run pytest tests/api/test_chat.py -q -k streaming`
Expected: FAIL (`unknown flag: streaming`).

- [ ] **Step 3: Implement.**
  - `on_event` holds delta text in a buffer and puts `("delta", {"text": buf})` when `monotonic() - last >= DELTA_EVERY`.
  - Any other event flushes the buffer first. `draft_end` is forwarded.
  - `run_turn(..., stream=is_on(cfg, "streaming"))`.
  - The `finally` flushes before `done`.
  - Docs: flags row; chat index; `context/decisions.md` entry "2026-12-20 Streaming shows text before any check": a future guardrail can only check the finished reply and send a `replace` event; one UI path for flag on and off.

- [ ] **Step 4: Run, expect PASS**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add server/flags.py config.example.yaml server/api/chat.py tests/api/test_chat.py context/flows/flags.md context/flows/chat/index.md context/decisions.md
git commit -m "feat(chat): streaming flag; deltas leave the chat API joined, at most every 50 ms (F-009)"
```

### Task 5: Browser events and reducer

**Files:**
- Modify: `ui/src/lib/stream.ts` (`toEvent`)
- Modify: `ui/src/features/chat/state.ts` (`ChatEvent`, `ChatItem`, `reduce`, `fromHistory`)
- Modify: `ui/src/features/chat/activity.ts` (`layout` `isStep`)
- Modify: `ui/src/lib/strings.ts` (`replyStopped: '_(The reply stopped before it finished.)_'`)
- Test: `ui/src/features/chat/state.test.ts`, `ui/src/features/chat/activity.test.ts`

**Interfaces:**
- Produces: `ChatEvent` adds `{ type: 'delta'; text: string }` and `{ type: 'draft_end' }`.
- Produces: the assistant `ChatItem` gains `status: 'arriving' | 'done' | 'stopped'` and an optional `step?: true`. `fromHistory` sets `status: 'done'`, or `'stopped'` when the text ends with `S.replyStopped`.
- Produces: reducer rules:
  - `delta` appends to the last item when it is an assistant item with `status: 'arriving'`; otherwise it adds one. Phase becomes `'answering'`.
  - `answer` replaces the arriving item's text with `a.text`, sets `messageId` and `status: 'done'`, or adds a done item when none is arriving (flag off).
  - `draft_end` sets the arriving item to `status: 'done', step: true`, phase `'thinking'`.
  - `error` while an item is arriving sets that item to `status: 'stopped'` and appends `'\n\n' + S.replyStopped` to its text, then adds the notice as today.
  - `stopped` keeps today's behavior.
- Produces: `layout` treats `s.item.kind === 'assistant' && s.item.step` as a step, in addition to today's rule.

- [ ] **Step 1: Write the failing tests:**

```ts
test('deltas build one arriving reply that answer completes', () => {
  let s = reduce(initialState, { type: 'send', text: 'hi' })
  s = reduce(s, { type: 'delta', text: 'Hel' })
  s = reduce(s, { type: 'delta', text: 'lo' })
  expect(s.items.at(-1)).toEqual({ kind: 'assistant', text: 'Hello', status: 'arriving' })
  s = reduce(s, { type: 'answer', text: 'Hello.', messageId: 9 })
  expect(s.items.at(-1)).toEqual({ kind: 'assistant', text: 'Hello.', messageId: 9, status: 'done' })
  expect(s.items).toHaveLength(2)
})

test('draft_end turns arriving text into a step', () => {
  let s = reduce(reduce(initialState, { type: 'send', text: 'hi' }), { type: 'delta', text: 'Let me check.' })
  s = reduce(s, { type: 'draft_end' })
  expect(s.items.at(-1)).toMatchObject({ status: 'done', step: true })
  expect(s.phase).toBe('thinking')
})

test('an error mid-reply keeps the text, marked stopped', () => {
  let s = reduce(reduce(initialState, { type: 'send', text: 'hi' }), { type: 'delta', text: 'Half' })
  s = reduce(s, { type: 'error', message: 'Something went wrong. Try again.' })
  expect(s.items.at(-2)).toEqual({ kind: 'assistant', text: 'Half\n\n' + S.replyStopped, status: 'stopped' })
})
```

In `activity.test.ts`: a `user` item followed by an assistant item with `step: true` and no tool yet gives an activity row holding that item.

- [ ] **Step 2: Run, expect FAIL**

Run: `cd ui && npx vitest run src/features/chat/state.test.ts src/features/chat/activity.test.ts`
Expected: the new tests fail.

- [ ] **Step 3: Implement** per the Interfaces block. Update the existing assistant-item literals in tests and fixtures to carry `status: 'done'` where the type now needs it.

- [ ] **Step 4: Run, expect PASS**

Run: `cd ui && npx vitest run && npm run lint`
Expected: all pass, lint at the baseline warning count.

- [ ] **Step 5: Commit**

```bash
git add ui/src/lib/stream.ts ui/src/lib/strings.ts ui/src/features/chat/state.ts ui/src/features/chat/activity.ts ui/src/features/chat/*.test.ts
git commit -m "feat(ui): delta and draft_end events; one arriving reply with a status (F-009)"
```

### Task 6: Paced words and block Markdown; delete the typewriter

**Files:**
- Delete: `ui/src/features/chat/useTypewriter.ts`
- Create: `ui/src/features/chat/usePacedText.ts`, `ui/src/features/chat/blocks.ts`
- Modify: `ui/src/features/chat/Markdown.tsx`, `ui/src/features/chat/ChatPage.tsx` (`Answer`, the `live` ref, `ReplyActions`, row wrapper), `ui/src/styles.css` (`.reveal`, `.md`)
- Test: `ui/src/features/chat/blocks.test.ts`, `ui/src/features/chat/Markdown.test.tsx`

**Interfaces:**
- Consumes: the assistant item `status` (Task 5).
- Produces: `splitBlocks(text: string): string[]`. It splits at blank lines that are outside a code fence; joining the blocks with `'\n\n'` gives back the text with blank-line runs collapsed.
- Produces: `settle(block: string): { text: string; plain: boolean }`, for the last block while it arrives.
  - A block inside an open fence, or a table (every non-empty line starts with `|`), gives `plain: true`, drawn as plain preformatted text.
  - Otherwise unclosed `**`, `*` and `` ` `` are closed in reverse order of opening, and an unfinished `[text](url` or `[text` becomes `text`.
- Produces: `usePacedText(text: string, arriving: boolean): string`.
  - It returns a prefix of `text` ending at a word boundary, advanced on `requestAnimationFrame` at `max(30, backlogWords)` words per second.
  - When not arriving and nothing was being paced, it returns the full `text` at once (flag off, history).
  - With reduced motion it returns `text`.
- Produces: `<Markdown text={string} arriving={boolean} />`. Each finished block renders through a `React.memo` component keyed by block index. Only the last block re-renders while arriving.

- [ ] **Step 1: Write the failing tests** in `blocks.test.ts`:

```ts
test('blank lines inside a fence do not split', () => {
  expect(splitBlocks('a\n\n```\nx\n\ny\n```\n\nb')).toEqual(['a', '```\nx\n\ny\n```', 'b'])
})
test('open fence and tables are held as plain text', () => {
  expect(settle('```py\nprint(1)')).toEqual({ text: '```py\nprint(1)', plain: true })
  expect(settle('| a | b |\n| - |')).toMatchObject({ plain: true })
})
test('unclosed emphasis, code and links are closed', () => {
  expect(settle('so **bold and *it').text).toBe('so **bold and *it***')
  expect(settle('run `ls').text).toBe('run `ls`')
  expect(settle('see [the docs](https://ex').text).toBe('see the docs')
})
```

In `Markdown.test.tsx`: rendering `<Markdown arriving text="Done para.\n\nstill **typ" />` shows a `<strong>typ</strong>`. Rerendering with more text in the last block keeps the first paragraph's DOM node (same element reference).

- [ ] **Step 2: Run, expect FAIL**

Run: `cd ui && npx vitest run src/features/chat/blocks.test.ts src/features/chat/Markdown.test.tsx`
Expected: FAIL (module not found).

- [ ] **Step 3: Implement.**
  - `Markdown.tsx` keeps every existing safety rule and the code block. While `arriving`, code-block copy buttons are hidden.
  - In `ChatPage.tsx`, `Answer` becomes `<Markdown text={usePacedText(it.text, it.status === 'arriving')} arriving={it.status === 'arriving'} />` inside a wrapper with `aria-busy={it.status === 'arriving'}`.
  - Remove the `live` ref and every use of it.
  - Show `ReplyActions` and feedback only when `status === 'done'`.
  - Assistant rows get class `fade` (opacity only), never `reveal`.
  - In `styles.css`, add `.fade { animation: ka-screen-o 220ms ease both }`, and with reduced motion no animation. Move `text-wrap: pretty` to `.md[data-done]`; `Markdown` sets `data-done` when not arriving.
  - Delete `useTypewriter.ts`.
  - The hidden status line (`role="status"`) says `S.replied` (`'Ka replied'`, new in `strings.ts`) once, when the last reply turns `done` in this session; nothing while it arrives.
  - Update `context/flows/chat/index.md` (browser half: pacing, blocks, hold-back) with the `flow-docs` skill.

- [ ] **Step 4: Run, expect PASS**

Run: `cd ui && npx vitest run && npm run lint && npm run build`
Expected: all pass, build succeeds, no import of `useTypewriter` left (`grep -rn useTypewriter src` prints nothing).

- [ ] **Step 5: Commit**

```bash
git add -A ui/src context/flows/chat/index.md
git commit -m "feat(ui): paced words and block Markdown for arriving replies; typewriter removed (F-009, KA-064)"
```

### Task 7: One scroll owner

**Files:**
- Modify: `ui/src/features/chat/follow.ts` (replace `followGrowth`)
- Modify: `ui/src/features/chat/ChatPage.tsx` (remove `toEnd`, the `[state.items, state.phase]` scroll effect, `onAnimationEnd`, `jump`, `lastTop`; use the controller)
- Modify: `context/flows/chat/index.md` (scrolling paragraph)
- Test: `ui/src/features/chat/follow.test.ts`

**Interfaces:**
- Produces: `createFollower(scroller: HTMLElement, content: HTMLElement): Follower` with:
  - `onScroll(): void`: an upward move of more than 2 px stops following; reaching `nearBottom` resumes it.
  - `pin(): void`: follow again and schedule a write; used on send and on opening a chat.
  - `following(): boolean`
  - `stop(): void`
- Every write is `scroller.scrollTop = scroller.scrollHeight`, instant, at most once per animation frame. A `ResizeObserver` on content and scroller schedules one while following. `nearBottom` stays as is.

- [ ] **Step 1: Write the failing tests** in `follow.test.ts`, replacing the `followGrowth` test:

```ts
test('follows growth at the bottom, once per frame', () => { /* stub ResizeObserver and rAF; fire twice in one frame; expect one write and scrollTop === scrollHeight */ })
test('scrolling up stops following until back at the bottom', () => { /* onScroll after scrollTop decreases by 50: fire growth, scrollTop unchanged; set scrollTop near bottom, onScroll, fire: pinned again */ })
test('pin follows again after the reader scrolled up', () => { /* ... */ })
```

Write each body with explicit `expect` calls on `scrollTop` and on the count of writes. Stub `requestAnimationFrame` to queue callbacks that the test flushes.

- [ ] **Step 2: Run, expect FAIL**

Run: `cd ui && npx vitest run src/features/chat/follow.test.ts`
Expected: FAIL (`createFollower` not exported).

- [ ] **Step 3: Implement.** `ChatPage` creates the follower in one effect bound to the refs. `onScroll` calls `follower.onScroll()`. `send` and `openChat` call `follower.pin()`. Remove the smooth `scrollTo`. Update the doc paragraph.

- [ ] **Step 4: Run, expect PASS**

Run: `cd ui && npx vitest run && npm run lint && npm run build`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add ui/src/features/chat/follow.ts ui/src/features/chat/follow.test.ts ui/src/features/chat/ChatPage.tsx context/flows/chat/index.md
git commit -m "feat(ui): one scroll owner, instant writes once per frame, follows only at the bottom (F-009, KA-064)"
```

### Task 8: Live check on a throwaway copy, docs and status

**Files:**
- Modify: `context/features.md` (F-009 status `in-progress` with the commits; check line)
- Modify: `context/issues/tracker.md` (KA-064 status `fixed` with the last commit hash; summary row too)

- [ ] **Step 1: Run a throwaway server.** Copy `config.yaml` to a scratch directory with `flags.streaming: true`, `data_dir` pointing to a scratch copy, port 8010. Run `uv run ka serve --port 8010` in the background and `cd ui && npm run build` first.
- [ ] **Step 2: Drive it in the browser pane.** Send one prompt asking for a short list, a 3-row table and a code block, then one prompt that needs a web search. Check each of these:
  - words appear progressively;
  - the lead-in text moves into the activity row;
  - the table and code show as plain text until closed;
  - nothing jumps sideways;
  - scrolling up stops following;
  - copy and feedback appear only at the end;
  - reloading the chat shows the same text.
  Record one screenshot per prompt in the scratchpad. Stop the server you started.
- [ ] **Step 3: Record a live OpenRouter stream** of a reasoning model with a tool call. Compare the stored `reasoning_details` with a non-streamed call's shape. If the shapes differ, fix `_join_details` with a test first (Task 1 file), and ledger the ruling.
- [ ] **Step 4: Update status.**
  - F-009: `in-progress`, with the commits and "flag off by default; iPhone check pending".
  - KA-064: `fixed` with the hash of this commit, since the fix ships behind the flag. `verified` comes only after the owner's iPhone screen recording.
- [ ] **Step 5: Run everything and commit**

Run: `uv run pytest -q && uv run ruff check . && (cd ui && npx vitest run && npm run lint)`
Expected: all pass.

```bash
git add context/features.md context/issues/tracker.md
git commit -m "docs: F-009 in progress behind the streaming flag; KA-064 fixed"
```
