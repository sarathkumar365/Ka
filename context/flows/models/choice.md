# Per-chat choice (store and API)

Each chat can carry a model and a thinking level, picked by the owner. They are saved on the chat (`conversations.model`, `conversations.effort`, migration 8) with the turn that carried them, and read back as an effective choice: whatever is no longer offered quietly becomes the default again. Every turn of that chat, and the conversation view, use the same effective choice, so what the owner sees is what answers.

```mermaid
flowchart LR
    B[POST /api/chat model, effort] --> E{picker enabled?}
    E -->|no| I[ignored, nothing stored]
    E -->|yes| M{model offered?}
    M -->|no| R1[422 That model is not offered.]
    M -->|yes| L{model lists effort?}
    L -->|no| R2[422 That model does not take this thinking level.]
    L -->|yes| T[Db.start_turn writes model, effort in the turn transaction]
    G[GET /api/conversations/id] --> F[effective_choice]
    W[chat worker, after the claim] --> F
    F --> O[model, effort or null]
    F -->|not both null| A[adapter_factory choice=]
```

## Rules (`server/api/models.py`)

- **Enabled:** the chat model's provider is `openrouter` and the booted route is `vendor` (no routing status, as in tests and the CLI, counts as vendor). Otherwise `model` and `effort` in a chat request are ignored, not validated and not stored, and `GET /api/models` lists only the default.
- **Offered (`offered_models`):** the configured chat model first, then each `models.chat.choices` entry the catalogue knows that takes tools and, when `models.chat.zdr` is set, has a zero-data-retention endpoint with tools. A dropped id is logged once per reason while the server runs, though every turn and view reads the list. A default the catalogue lacks is still listed, with no efforts, no vision and `can_turn_off` false.
- **Storing:** only when the request names a model or an effort. `Db.start_turn` calls `requested_choice` inside its transaction with the choice stored at that moment, so two tabs cannot merge from a stale read. `model` alone, naming another model than the effective one, stores effort null: a switch starts at the new model's default (design decision 4), even when the new model lists the old level; the same model again keeps it. `effort` alone is checked against the chat's effective model.
- **Effective (`effective_choice`):** with the picker off it is null and null, whatever is stored. Otherwise a stored model no longer offered reads as null; a stored effort the effective model does not list reads as null. The conversation view returns it as `model` and `effort`.
- **The turn (`api/chat.py`):** the worker reads the stored choice after `start_turn` (only a claim writes it, and this chat holds it) and takes the effective one. Both null: `adapter_factory()`, the configured model and effort. Otherwise `adapter_factory(choice=...)` builds the chosen ones ([config](../config.md), routing); images and thinking follow the model asked first.
- **Models list:** `GET /api/models` returns `{default: {model, effort}, models: [{id, name, vision, efforts, default_effort, can_turn_off}], enabled}`. `none` is in `efforts` only for models that can turn thinking off.
- **Catalogue:** `ka serve` loads one `Catalog` (`Config.model_catalog_path`) and gives it to the adapter factories and to `create_app` (`app.state.catalog`; without one the app loads its own). The refresh task updates it in place ([catalogue](catalogue.md)).

## Worked example

Chat model `openai/gpt-6.1-terra`, choices `moonshotai/kimi-k3.1-pro` and `z-ai/glm-5.3`. The owner sends `{model: kimi, effort: none}`: kimi lists `none`, so the chat is saved with both. Next message `{model: glm}`: glm has no `none`, so the effort is stored as null. Each of those turns is built with that choice: the kimi turn asks kimi with `reasoning: {effort: none}`, the glm turn asks glm at its own default effort, and a photo in the glm chat reaches the model as "cannot see images" (the catalogue lists glm as text only). A later config edit removes glm from `choices`: the conversation view returns `model: null` and the next turn answers on terra.

## Failure cases

| Case | Result |
|---|---|
| Model id over 200 characters | 422 from the request schema |
| Model not in the offered list | 422 `That model is not offered.`; nothing saved, no chat created |
| Effort the chosen model does not list | 422 `That model does not take this thinking level.`; nothing saved |
| Picker off (local route, non-OpenRouter chat model) | Fields ignored; a choice stored earlier reads as null and the turn uses the configured route |
| Choice without tools, or without a ZDR tools endpoint while `zdr` is on | Not offered; a stored one reads as the default |
| Stored model or effort no longer valid | Read as null (default) by the view and the turn; the stored row is not rewritten |
| Catalogue file missing or empty | Only the default is listed, with no efforts; any effort request gets 422 |
