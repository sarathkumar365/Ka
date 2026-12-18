# Per-chat choice (store and API)

Each chat can carry a model and a thinking level, picked by the owner. They are saved on the chat (`conversations.model`, `conversations.effort`, migration 8) with the turn that carried them, and read back as an effective choice: whatever is no longer offered quietly becomes the default again. Today the code only stores and returns the choice; the turn still runs on the configured chat model.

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
    F --> O[model, effort or null]
```

## Rules (`server/api/models.py`)

- **Enabled:** the chat model's provider is `openrouter` and the booted route is `vendor` (no routing status, as in tests and the CLI, counts as vendor). Otherwise `model` and `effort` in a chat request are ignored, not validated and not stored, and `GET /api/models` lists only the default.
- **Offered (`offered_models`):** the configured chat model first, then each `models.chat.choices` entry the catalogue knows that takes tools and, when `models.chat.zdr` is set, has a zero-data-retention endpoint with tools. A dropped id is logged once with the reason. A default the catalogue lacks is still listed, with no efforts, no vision and `can_turn_off` false.
- **Storing:** only when the request names a model or an effort. `Db.start_turn` calls `requested_choice` inside its transaction with the choice stored at that moment, so two tabs cannot merge from a stale read. `model` alone keeps the stored effort if the new model lists it, else stores null (the new model's default). `effort` alone is checked against the chat's effective model.
- **Effective (`effective_choice`):** a stored model no longer offered reads as null; a stored effort the effective model does not list reads as null. The conversation view returns it as `model` and `effort`.
- **Models list:** `GET /api/models` returns `{default: {model, effort}, models: [{id, name, vision, efforts, default_effort, can_turn_off}], enabled}`. `none` is in `efforts` only for models that can turn thinking off.
- **Catalogue:** the app builds one `Catalog` at `<data repo>/local/model_catalog.json` (`Config.model_catalog_path`), loads it and keeps it on `app.state.catalog`. Nothing is fetched here.
- **Text limit:** `ChatBody.text` over 8000 characters is a 422 whose first `msg` is `Value error, That message is too long (8,000 characters at most). Attach it as a file instead.`

## Worked example

Chat model `openai/gpt-6.1-terra`, choices `moonshotai/kimi-k3.1-pro` and `z-ai/glm-5.3`. The owner sends `{model: kimi, effort: none}`: kimi lists `none`, so the chat is saved with both. Next message `{model: glm}`: glm has no `none`, so the effort is stored as null. A later config edit removes glm from `choices`: the conversation view returns `model: null`. (The turn itself still answers on the configured chat model for now.)

## Failure cases

| Case | Result |
|---|---|
| Model id over 200 characters | 422 from the request schema |
| Model not in the offered list | 422 `That model is not offered.`; nothing saved, no chat created |
| Effort the chosen model does not list | 422 `That model does not take this thinking level.`; nothing saved |
| Picker off (local route, non-OpenRouter chat model) | Fields ignored; the chat is saved and answered as before |
| Choice without tools, or without a ZDR tools endpoint while `zdr` is on | Not offered; a stored one reads as the default |
| Stored model or effort no longer valid | Read as null (default); the stored row is not rewritten |
| Catalogue file missing or empty | Only the default is listed, with no efforts; any effort request gets 422 |
