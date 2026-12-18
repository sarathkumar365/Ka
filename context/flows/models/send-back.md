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

## What is stored (`server/agent/loop.py`)

Every assistant message the loop saves, from every caller (chat, loops, `ka chat`), gets `model` (`Reply.model`, the model that answered; empty when the adapter does not say) and, only when the reply had any, `reasoning_details` exactly as returned. The tool-call message and the final answer both carry them. The "stopped after N tool calls" message has no reply, so it stores no `model`. The UI items (`to_items`), search rows, nightly extraction and the traces read only `role`, `content` and `tool_calls`; the thinking never reaches them (`TracedAdapter` drops `reasoning_details` from the span input).

## What is sent (`context.thinking_for`)

The last step of building the model copy, after `expand` and `_with_now`, on every model call: returns copies in which no message has `model` (providers refuse the key) and an assistant message keeps `reasoning_details` only when its `model` equals the model this call asks first and that model is not empty. The asked model is `adapter.model`, read once before `adapter.complete`; wrappers (`DailyLimitAdapter`, `BudgetAdapter`) read the inner adapter's live, so the chat's chosen model decides it. Messages stored before this change have no `model` and send nothing.

## Worked example

Chat model `m1`, two tool calls then an answer. Call 1 sends no thinking; call 2 sends call 1's blocks; call 3 sends both. If a fallback `fb` answered step 1, its blocks were stored under `fb` and `m1` never sees them. The owner switches the chat to `m2` for the next message: every stored block is `m1`'s, so `m2` gets none, and switching back sends them again.

## Failure cases

| Case | Result |
|---|---|
| Reply has no `model` | Stored with `model: ""`; its thinking is never sent |
| Adapter has no `model` | Asked model is empty: no thinking is sent |
| Provider refuses the thinking (400) | The adapter repeats the call once without it ([models](index.md)) |
| Provider's answering name differs from the adapter's (for example a dated slug) | No match, so no thinking is sent: safe, but the model loses it; check in live use |
