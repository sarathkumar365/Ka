# Models: the picker in the chat (UI)

Part of [models](index.md). A chip above the composer shows the model and thinking level the open chat answers with; tapping it opens a sheet to pick another offered model and, when the model has them, a thinking level. The pick stays in the page until the next send carries it, and the server saves it with that turn ([choice](choice.md)).

```mermaid
flowchart LR
    M[GET /api/models] --> P[ModelPicker]
    C[GET /api/conversations/id: model, effort] --> S[stored]
    S --> P
    P -->|onChange| L[choice, local]
    L --> X[changes stored vs choice]
    S --> X
    X -->|only what differs| B[POST /api/chat model?, effort?]
    B -->|conversation frame| S
```

## Pieces (`ui/src/features/chat/`)

- **`modelChoice.ts`:** `Choice` is `{model, effort}`, null meaning the default, as the server returns it. `shown` turns a choice into what the server would use (`routing._chosen`): no model is the configured one; no effort is the configured level on the configured model, else the model's own `default_effort`. `chipLabel` drops OpenRouter's `Vendor: ` prefix and adds `· Thinking: <word>` (`off` for `none`), or the name alone when the model has no efforts. `pickModel` resets the effort to the new model's `default_effort`, so a level from the old model never carries over.
- **`ModelPicker.tsx`:** the chip and the sheet. Each model row shows its full name and an image icon when `vision`; under the selected one a segmented row of its `efforts` in the server's order, `none` shown as `Off` and only when `can_turn_off`. Hidden when `enabled` is false (local modes, non-OpenRouter chat model); the chip is disabled while a turn runs. Closes on the scrim or Escape.
- **`ChatPage.tsx`:** keeps `stored` (from the conversation view, or nothing for a new chat) and `choice`. A send adds `changes(list, stored, choice)`: `model` when the shown model differs, `effort` when the shown level differs. The `conversation` frame means the turn claim saved it, so `stored` becomes the sent choice.

**Why compare what is shown, not the raw fields.** Raw `null` and the default's id mean the same model; sending them anyway would store a choice the owner never made. Comparing the resolved pair sends nothing when nothing would answer differently.

## Worked example

Config chat model `openai/gpt-6.1-terra` (default effort medium), choice `anthropic/claude-opus-5.5`. A new chat shows `GPT-6.1 Terra · Thinking: medium`. The owner picks Opus: the row resets to `high` (its default); they tap `low`, and the chip reads `Claude Opus 5.5 · Thinking: low`. The send carries `model` and `effort`; the next send in that chat carries neither. Reopening the chat loads `model: opus, effort: low` from the conversation view. Switching back to Terra and tapping `Off` sends `effort: none`.

## Failure cases

| Case | Result |
|---|---|
| Model list not loaded or empty | No chip; sends carry no choice |
| 422 (model no longer offered, level not listed) | The readable copy shows in the thread through `errorText`; `stored` is unchanged |
| A stored choice the server no longer accepts | The conversation view returns it as null, so the chip shows the default |
| Model with efforts but no `default_effort`, switched to from a level it lists | No `effort` is sent and the server keeps the old level; the chip shows the model default until the chat is reopened |
