# Models: the picker in the chat (UI)

Part of [models](index.md). A chip above the composer shows the model and thinking level the open chat answers with; tapping it opens a small menu just above it, as in the Claude apps, to pick another offered model and, when the model has them, a thinking level. The pick stays in the page until the next send carries it, and the server saves it with that turn ([choice](choice.md)).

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

- **`modelChoice.ts`:** `Choice` is `{model, effort}`, null meaning the default, as the server returns it. `shown` turns a choice into what the server would use (`routing._chosen`): no model is the configured one; no effort is the configured level on the configured model, else the model's own `default_effort` (shown only: with no effort chosen the request names none, the provider applies it). `chipLabel` drops OpenRouter's `Vendor: ` prefix (text before the first colon, no slash, followed by a space and more text; otherwise the full name) and adds `· Thinking: <word>` (`off` for `none`), or the name alone when the model has no efforts. `pickModel` resets the effort to where a fresh chat starts: the configured level for the configured model, else the new model's `default_effort`, so a level from the old model never carries over.
- **`ModelPicker.tsx`:** the chip (a plain text button: model name, level, a down arrow; its accessible name is the full `chipLabel`) and the core `Menu` opening above it (`placement="above-start"`, a popup so the chat stays in view). Each model is a `MenuItem` with `checked` (name, image icon when `vision`, check on the selected one); picking one closes the menu. Below a `MenuSeparator`, a Thinking group of `MenuItem checked keepOpen` items for the selected model's `efforts` in the server's order, `none` shown as `Off` and only when `can_turn_off`; arrow keys reach them and a level keeps the menu open. Hidden when `enabled` is false (local modes, non-OpenRouter chat model); the chip is disabled while a turn runs. Closes on a tap outside, the chip, Escape or Tab, and when a turn starts: the picker remounts the Menu on `disabled`, so it does not reopen after the turn.
- **`ChatPage.tsx`:** keeps `stored` (from the conversation view, or nothing for a new chat) and `choice`. A send adds `changes(list, stored, choice)`: `model` when the shown model differs; `effort` when the shown level differs from what the server would store without it (on a switch that is null, the new model's starting level). The `conversation` frame means the turn claim saved it, so `stored` becomes `afterSend(stored, sent)`, the same pair the server stored.

**Why compare what is shown, not the raw fields.** Raw `null` and the default's id mean the same model; sending them anyway would store a choice the owner never made. Comparing the resolved pair sends nothing when nothing would answer differently.

## Worked example

Config chat model `openai/gpt-6.1-terra` (default effort medium), choice `anthropic/claude-opus-5.5`. A new chat shows `GPT-6.1 Terra · Thinking: medium`. The owner picks Opus: the Thinking row resets to `high` (its default); they tap `low`, and the chip reads `Claude Opus 5.5 · Thinking: low`. The send carries `model` and `effort` (a switch alone would store Opus's default); the next send in that chat carries neither. Had they kept `high`, the send would carry `model` only. Reopening the chat loads `model: opus, effort: low` from the conversation view. Switching back to Terra and tapping `Off` sends `effort: none`.

## Failure cases

| Case | Result |
|---|---|
| `GET /api/models` fails or lists nothing | No chip and no error shown (on purpose: the chat still works on the default); sends carry no choice |
| 422 (model no longer offered, level not listed) | The readable copy shows in the thread through `errorText`; `stored` is unchanged |
| A stored choice the server no longer accepts | The conversation view returns it as null, so the chip shows the default |
