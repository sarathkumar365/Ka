# Models: storing and sending the thinking back

A reasoning model that calls tools needs its own earlier thinking on the next call, or it loses the thread mid-task. The loop stores each reply's `reasoning_details` with the reply and puts them back in the model copy for the model that wrote them, and for no other: a different model cannot read them and the provider may refuse them.

```mermaid
flowchart LR
    R[Reply: text, model, reasoning_details] --> M[stored assistant message]
    M --> H[history]
    H --> T{thinking_for: message model equals the model asked?}
    T -->|yes| K[keeps reasoning_details]
    T -->|no| D[drops reasoning_details]
    K & D --> C[model copy, never has a model key]
```

## What is stored (`server/agent/core/loop.py`, saved through `KaSession.save` in `server/agent/turn.py`)

Every assistant message the loop saves, from every caller (chat, loops, `ka chat`), gets `model` and, only when the reply had any, `reasoning_details` exactly as returned. `model` is `Reply.model`, the model that answered (empty when the adapter does not say). The adapter maps the provider's answering name back to the id Ka asked for (the chosen model or a fallback sent in that call), matching exactly or by the catalogue's dated `canonical_slug` (`openai/gpt-6.1-terra-20261026` becomes `openai/gpt-6.1-terra`); a name matching neither is kept as is and logged once. The tool-call message and the final answer both carry them. The "stopped after N tool calls" message has no reply, so it stores no `model`. The UI items (`to_items`), search rows and nightly extraction read only `role`, `content` and `tool_calls`; the trace input (`TracedAdapter`) drops `reasoning_details`, so the thinking never reaches the UI or a trace.

## What is sent (`context.thinking_for`)

The last step of building the model copy, after `expand` and `_with_now`, on every model call: returns copies in which no message has `model` (providers refuse the key) and an assistant message keeps `reasoning_details` only when its `model` equals the model this call asks first and that model is not empty. The asked model is `adapter.model`, read once per turn in `run_turn` (`KaSession.asked`). On every adapter `model` means only "the model asked first": the wrappers (`DailyLimitAdapter`, `BudgetAdapter`, `TracedAdapter`) read the inner adapter's live, and `FallbackAdapter.model` is always its primary. Who answered is `Reply.model` (the trace span's `gen_ai.response.model` and the loop cost cap use it), so a backup's thinking is stored under the backup and never sent to the primary. Messages stored before this change have no `model` and send nothing.

## Worked example

Chat model `m1`, two tool calls then an answer. Call 1 sends no thinking; call 2 sends call 1's blocks; call 3 sends both. If a fallback `fb` answered step 1, its blocks were stored under `fb` and `m1` never sees them. The owner switches the chat to `m2` for the next message: every stored block is `m1`'s, so `m2` gets none, and switching back sends them again.

## Failure cases

| Case | Result |
|---|---|
| Reply has no `reasoning_details` | Nothing stored, nothing sent; seen live 2026-12-18 on terra on short tool steps, with and without effort `medium` asked ([KA-055](../../issues/tracker.md)) |
| Reply has no `model` | Stored with `model: ""`; its thinking is never sent |
| Adapter has no `model` | Asked model is empty: no thinking is sent |
| Provider refuses the thinking (400) | The adapter repeats the call once without it ([models](index.md)) |
| Provider answers under a dated slug | Mapped to the requested id through `canonical_slug`, so the thinking is sent back |
| Provider answers under a name that is neither the id nor a slug of the request | Kept as is with one warning; it matches nothing, so no thinking is sent |
| Local first, backup answers step 1 | Stored under the backup's name; step 2 asks the primary and gets none of it |
