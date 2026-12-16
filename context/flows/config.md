# Flow: config and secrets

**Summary.** `load_config` reads one `config.yaml` (or the file `KA_CONFIG` points at) into a strict `Config` model; everything else (data repo path, one model per task category, feature flags, allowed UI hosts, Google settings) comes from it. Paths for the database, finance CSVs, statements, Google tokens and the denylist are all derived from `data_repo/local`, so personal state never sits in the code repo. API keys come only from the environment, filled from `.env` by `load_env`, and are never stored in config or logged.

```mermaid
flowchart LR
    E[.env] -->|load_env| OS[os.environ]
    Y[config.yaml or KA_CONFIG] -->|load_config| C[Config]
    C --> P[data_repo/local/ka.db, finance, statements, google, denylist.txt]
    C --> F[flags]
    C --> M[models.classification, extraction, chat, reasoning, grading]
    OS -->|OPENAI_API_KEY, OPENROUTER_API_KEY| A[build_adapter]
    M --> A
```

## Worked example

`ka serve` first calls `load_env()` (`server/env.py`): each `KEY=value` line of `.env` goes into `os.environ`, and the file wins over a variable already exported in the shell, because a stale exported key would otherwise silently beat the one just put in `.env`. `load_config` (`server/config.py`) then picks `config.yaml` in the working folder, or the path in `KA_CONFIG` (tests and smoke runs point this at scratch copies so the real data repo is never touched). Validation is strict: `data_repo` is expanded from `~`; a model with `zdr`, `only`, `fallbacks`, `cache` or `reasoning` must be an OpenRouter model; `models` keys are the five categories plus `local`, and `models.grading` must come from a different family than `models.chat`. `config.yaml` holds platform settings only: `user_id` or `repo_root` there is an error, and `google.drive_folder_id`/`sheet_id` are ignored with a warning, because each account sets its own in Settings. The derived properties (`db_path`, `finance_dir`, `statements_dir`, `google_dir`, `denylist_path`) all sit under `data_repo/local`, which the data repo git-ignores. `build_adapter` reads the provider's key from the environment at call time and fails with `OPENAI_API_KEY not set` (or the OpenRouter equivalent) instead of sending an empty key.

Feature flags are plain booleans in `flags`; a missing flag means off, unknown names are rejected, and every check goes through `server.flags.is_on` (see `flags.md`). Settings shows the known flags read-only; they are changed only in the file. API keys are listed by name in `.env.example`.

## Voice

`voice:` sets speech-to-text for the chat mic (flag `voice`): `provider: openai`, `model` (default `gpt-4o-mini-transcribe`), optional `language` and `base_url`. The key is `OPENAI_API_KEY`. `base_url` can point at a local OpenAI-compatible Whisper server later with no code change. See [voice](voice/index.md).

## Models by task category

Decided 22 Nov 2026 (KA-014): each job asks for a category, and `config.yaml` names one model per category. `JOB_CATEGORY` (`server/config.py`) is the map: chat to `chat`; loops to `reasoning`; nightly extraction and page summaries to `extraction`; category suggestions to `classification`; the eval judge to `grading`. `Config.model_for(category)` returns that model; a category left out uses `chat`, so one model is enough to start, but `grading` never falls back, because a judge from the model's own family tends to favour its answers. Family is the text before the first `/` of the OpenRouter id, checked at load. `local` stays for `ka chat --local` and `ka extract --local`. Intake keeps the chat model, as the web onboarding does.

Each category in `config.example.yaml` has the spec's frontier primary as `model` and the open-source primary then the fallback as `fallbacks`; swap the open-source one in as `model` to try it. Picks come from blog rankings and wait on Ka's evals. OpenRouter-only options: `zdr`, `only`, `fallbacks` (sent as the `models` list, so OpenRouter tries them in order), `cache` (the system prompt becomes a text part with `cache_control: ephemeral`) and `reasoning`: `off|low|medium|high`. `off` is sent as `effort: "none"`, OpenRouter's documented way to turn thinking off; classification and extraction run with it off because they are cheap, short jobs. A model that cannot turn thinking off rejects `none`, so pick one that can for those jobs.

The separate private model route (`private_models`, `ChainAdapter`, flag `private_routing`) was removed the same day: finance chats use `models.chat` like any other. The private marker on a conversation stays; see [chat](chat/index.md#private-chats). The adapter reads `usage.cost` and `prompt_tokens_details.cached_tokens` into `Usage`, and tracing records them.

## Prices

`prices` (model id to dollars per million input and output tokens) lets the loop cost cap count calls whose provider reports no cost (OpenAI, Ollama). A model not listed counts at the dearest listed price; with no prices the cap sees only reported costs (`estimate_cost`, `server/loops/runner.py`).

## Spend caps

`daily_model_calls` (default 500) caps model calls per account per server day. `DailyLimitAdapter` (`server/usage.py`) wraps every adapter made for an account (chat, the page summariser, loops, intake, category suggestions) and counts in the `model_usage` table with one `insert ... on conflict ... where calls < cap`, so the check and the count are one statement across threads and restarts. Calls, not dollars, because OpenAI reports no cost and `prices` may be empty. `max_output_tokens` per model (default 8000, reasoning tokens included) caps one reply; it goes out as `max_completion_tokens` to OpenAI, whose reasoning models refuse `max_tokens`, and as `max_tokens` to OpenRouter and Ollama.

## Why this way

- **One file, strict model.** A wrong key or value stops startup with a message instead of running half-configured.
- **Keys only in the environment.** Config can be shown in Settings and copied between machines without leaking secrets.
- **Old keys fail loudly.** `models.default`, `small`, `grader` and `private_models` stop startup with a message naming the new key, rather than silently using a fallback the owner did not choose.

## Failure cases

| Case | Result |
|---|---|
| No `config.yaml` and no `KA_CONFIG` | `ConfigError: config not found … Copy config.example.yaml to config.yaml` |
| Invalid YAML or unknown/wrong field | `ConfigError` naming the file and field |
| `models.default`, `small` or `grader` | `ConfigError` naming the new key (`models.default is now models.chat`, ...) |
| `private_models`, or flag `private_routing` | `ConfigError`: removed on 22 Nov |
| `models.grading` from the same family as `models.chat` | `ConfigError`: different family needed |
| A job needs `grading` and none is set | `ConfigError: no models.grading in config.yaml` |
| API key missing when a model is called | `AdapterError: OPENAI_API_KEY not set`; the turn fails with that message |
| `.env` missing | ignored; keys must then be exported in the shell |

Source: `server/config.py`, `server/env.py`, `config.example.yaml`

Interview questions: [config.interview.md](interview/config.interview.md)
