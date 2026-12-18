# Models: catalogue

Part of [models](index.md). The catalogue fetches each configured OpenRouter model's public record, keeps it raw on disk, and derives tools, vision, thinking efforts and a ZDR check on read.

```mermaid
flowchart LR
    C[config.yaml models] --> I[configured_openrouter_ids]
    I --> R[Catalog.refresh]
    R -->|GET /model/id, GET /endpoints/zdr| O[OpenRouter]
    R --> F[(local/model_catalog.json)]
    F -->|load at start| M[Catalog in memory]
    T[ka serve refresh task, daily] -->|stale| R
    M --> K[capabilities id]
    K --> U[adapter, picker, images]
```

## Catalogue (`server/integrations/openrouter_catalog.py`)

- **Why raw:** the whole `data` record per model plus its ZDR endpoint entries are stored, so a later feature can read a field v1 ignores without a new fetch. Capabilities are derived on every read, never stored.
- **Where:** memory on a `Catalog`, and `<data repo>/local/model_catalog.json` (`{fetched_at, models, zdr}`) so a restart offline still has it. Public data, so not in the database.
- **Why not hand-kept:** a config list of capabilities goes stale (the old `vision` config flag had); OpenRouter publishes the same facts.
- **Which models:** `configured_openrouter_ids` takes every OpenRouter category's `model`, `fallbacks` and `choices`, de-duplicated, order kept.

Derived by `Catalog.capabilities`:

| Field | Rule |
|---|---|
| `vision` | `image` in `architecture.input_modalities` |
| `tools` | `tools` in `supported_parameters` |
| `efforts`, `default_effort` | `reasoning.supported_efforts`, `reasoning.default_effort`; empty when no `reasoning` object |
| `can_turn_off` | `reasoning` present, not `mandatory`, `none` in efforts |
| `zdr_ok` | some ZDR endpoint for the id lists `tools` |
| `max_completion_tokens` | largest among its ZDR endpoints, else `top_provider.max_completion_tokens` |

## Worked example

`z-ai/glm-5.3` is the chat model. `Catalog.refresh(["z-ai/glm-5.3"])` fetches `https://openrouter.ai/api/v1/model/z-ai/glm-5.3` through `http_get_json` (httpx, 20 s timeout, 404 becomes `None`) and the ZDR list, keeps the ZDR entries whose `model_id` matches, and writes the file via a temp file and `os.replace`, so a crash never leaves half a file. Its record says `reasoning: {mandatory: true, supported_efforts: [max, high, low], default_effort: max}` and input modalities `[text]`. `capabilities` returns `efforts=("max","high","low")`, `can_turn_off=False` (mandatory), `vision=False`, `tools=True`, and `max_completion_tokens` as the largest ZDR endpoint limit. After a restart, `load()` reads the file; `is_stale(now)` is true once `fetched_at` is over 24 hours old.

## Refresh (`server/api/app.py` `_refresh_catalog`)

`ka serve` starts one asyncio task in the app lifespan (only with the scheduler on, and only when config names an OpenRouter model). It refreshes when the copy is stale, in a worker thread (`asyncio.to_thread`) so the fetches never block requests, then sleeps 24 hours, or 1 hour when the copy is still stale (a failed refresh: the first start has no copy, so a day's wait would mean a day with no images or choices); shutdown cancels it. One task for the server, not a per-account job, because every account shares the catalogue. It updates the same `Catalog` the routing and the picker read, so new records apply from the next turn without a restart. `ka check` reads the saved file (no network) and prints `warning: not in the model catalogue (ka serve fetches it): ...` for each configured id it lacks.

## Failure cases

| Case | Result |
|---|---|
| Network error, bad status, malformed body, ZDR list 404, or no model record fetched | One warning, old file and memory untouched; the refresh task tries again in an hour |
| Disk write fails during refresh, or anything else the refresh raises | One warning naming the error type; the task keeps running and tries again in an hour |
| Corrupt or partial file at load | One warning, empty catalogue |
| OpenRouter 404 for one id | That id is skipped with one warning; the others are stored |
| No file, no network | Empty catalogue: `capabilities` is `None`, `is_stale` is true |
| Model has no `reasoning` object | `efforts` empty, `can_turn_off` false: no thinking control offered |
| Model not in the catalogue | `capabilities` is `None`: usable, with no thinking control, no images and no fallback filtering; `ka check` names it |

Recorded API shapes used by the tests live in `tests/fixtures/openrouter/` (six model records and a ZDR list trimmed to those ids, fetched 2026-12-18).

## Config (`server/config.py`)

- **Effort words:** `Effort` is `none|minimal|low|medium|high|xhigh|max`. `reasoning: off` in YAML loads as `none`. The adapter sends the word as is (`effort` for OpenRouter, `reasoning_effort` for OpenAI itself); OpenAI takes only `none`.
- **`models.chat.choices`:** a list of OpenRouter ids the picker offers beside `model`, checked on load like `fallbacks` (OpenRouter only). A choice in the grading model's family raises `ConfigError` naming `models.chat.choices`, because the owner could pick it and the judge would grade its own family.
- **`vision` is gone:** a `vision` key fails the load as an unknown key; whether a model takes images is read from the catalogue.
