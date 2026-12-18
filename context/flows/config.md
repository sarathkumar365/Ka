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

`ka serve` first calls `load_env()` (`server/env.py`): each `KEY=value` line of `.env` goes into `os.environ`, and the file wins over a variable already exported in the shell, because a stale exported key would otherwise silently beat the one just put in `.env`. `load_config` (`server/config.py`) then picks `config.yaml` in the working folder, or the path in `KA_CONFIG` (tests and smoke runs point this at scratch copies so the real data repo is never touched). Validation is strict: `data_repo` is expanded from `~`; a model with `zdr`, `only`, `fallbacks`, `choices` or `cache` must be an OpenRouter model, `reasoning` is refused on Ollama, and an OpenAI model takes only `reasoning: off` (KA-034); `models` keys are the five categories plus `local`, and `models.grading` must come from a different family than `models.chat` and every `models.chat.choices` entry (a chat fallback in the grader's family only warns; a choice is a model the owner can pick, so it fails the load). A `vision` key is an unknown key and fails the load: image support comes from the model catalogue ([models](models/index.md)). `config.yaml` holds platform settings only: `user_id` or `repo_root` there is an error, and `google.drive_folder_id`/`sheet_id` are ignored with a warning, because each account sets its own in Settings. The derived properties (`db_path`, `finance_dir`, `statements_dir`, `google_dir`, `attachments_dir`, `model_catalog_path`, `denylist_path`) all sit under `data_repo/local` (the database, catalogue and denylist under the shared repo root, as `db_path` does), which the data repo git-ignores. `build_adapter` reads the provider's key from the environment at call time and fails with `OPENAI_API_KEY not set` (or the OpenRouter equivalent) instead of sending an empty key.

Feature flags are plain booleans in `flags`; a missing flag means off, unknown names are rejected, and every check goes through `server.flags.is_on` (see `flags.md`). Settings shows the known flags read-only; they are changed only in the file. API keys are listed by name in `.env.example`.

## Voice

`voice:` sets speech-to-text for the chat mic: `provider: openai`, `model` (default `gpt-4o-mini-transcribe`), optional `language` and `base_url`. The key is `OPENAI_API_KEY`. `base_url` can point at a local OpenAI-compatible Whisper server later with no code change. See [voice](voice/index.md).

## Models by task category

Decided 22 Nov 2026 (KA-014): each job asks for a category, and `config.yaml` names one model per category. `JOB_CATEGORY` (`server/config.py`) is the map: chat to `chat`; loops to `reasoning`; nightly extraction and page summaries to `extraction`; category suggestions to `classification`; the eval judge to `grading`. `Config.model_for(category)` returns that model; a category left out uses `chat`, so one model is enough to start, but `grading` never falls back, because a judge from the model's own family tends to favour its answers. Family is the text before the first `/` of the OpenRouter id, checked at load. `local` stays for `ka chat --local` and `ka extract --local`. Intake keeps the chat model, as the web onboarding does.

Each category in `config.example.yaml` has the spec's frontier primary as `model` and the open-source primary then the fallback as `fallbacks`; swap the open-source one in as `model` to try it. Picks come from blog rankings and wait on Ka's evals. OpenRouter-only options: `zdr`, `only`, `fallbacks` (sent as the `models` list, so OpenRouter tries them in order), `choices` (the other models the per-chat picker offers; they are not sent as fallbacks) and `cache` (the system prompt becomes a text part with `cache_control: ephemeral`). `reasoning` takes `off`, `none`, `minimal`, `low`, `medium`, `high`, `xhigh` or `max` and works on OpenRouter and OpenAI. `off` is read as `none` on load (so `ModelConfig.reasoning` never holds `off`), and `none` is sent as `effort: "none"`, OpenRouter's documented way to turn thinking off; OpenAI reads it as the top-level `reasoning_effort` instead. OpenAI allows only `off` because its chat completions refuse tools with any other effort (KA-034); use the same model through OpenRouter for more. A model that refuses the field (no reasoning, or no `none`) is called again without it, and the adapter remembers that; classification and extraction run with it off because they are cheap, short jobs. A model that cannot turn thinking off rejects `none`, so pick one that can for those jobs. `build_adapter` and `OpenAICompatAdapter` take a `capabilities` lookup (the catalogue); when it knows the model, `none` is sent only if the model can turn thinking off, and fallbacks that cannot take the effort or images are left out of the `models` list. Without a lookup nothing is filtered. `ka serve` (through `build_job_factories(capabilities=...)`), `ka chat` and `ka loops run` pass the saved catalogue's lookup; page summaries and the one-off CLI jobs (suggest, intake, extract) build without one. Each serve factory takes an optional `choice`, and only the chat passes one ([choice](models/choice.md)): on the vendor route `adapter_for` copies the chat `ModelConfig` with the chosen `model`, the chosen effort as `reasoning` (no effort chosen: the configured `reasoning` for the configured model, the chosen model's own default for any other), and the chosen model taken out of `fallbacks` so it is never its own backup. Local modes ignore the choice: `local_only` builds the local model and the vendor half of `local_first` is the configured chat model, so nothing picked in the UI sends a local-only chat to a vendor.

The separate private model route (`private_models`, `ChainAdapter`, flag `private_routing`) was removed the same day: finance chats use `models.chat` like any other. The private marker on a conversation stays; see [chat](chat/index.md#private-chats). The adapter reads `usage.cost` and `prompt_tokens_details.cached_tokens` into `Usage`, and tracing records them.

## Local model mode

Experiment behind flag `local_models`. `model_mode` is `vendor` (default, unchanged behaviour), `local_first` (try the local model, send the same call to the vendor model on any failure) or `local_only` (never call a vendor). A mode other than `vendor` with the flag off is a `ConfigError`. `ka serve --mode` overrides the file for one run; other CLI commands ignore the mode. The mode is read once at boot because adapters are built then.

At boot `build_job_factories` (`server/agent/routing.py`) probes Ollama (`:11434`), LM Studio (`:1234`) and llama.cpp (`:8080`), skipping Ka's own port, 0.5 s each (`server/agent/local_detect.py`). The local model is `models.local` when set (it must be `provider: ollama`, with `base_url` for other servers, and is tried even if it was not up at boot), else the first model found that is not an embedding model. With neither, `local_first` warns and runs vendor only; `local_only` stops with `no local model server found; start one or set models.local`.

Example: Ollama runs with `qwen3:8b`, mode `local_first`. Each job gets a `FallbackAdapter`: one try on the local model, and on any failure (down, timeout, a 400 from a model without tool support, a reply that is empty or cannot be read) the same call goes to the category's vendor model, and the fallback is counted for Settings. Traces and the loop cost cap name the model that answered (`Reply.model`; an adapter's `model` is always the one asked first). In `local_only` there is no vendor adapter and no vendor key is needed. The eval judge and voice are never routed locally, so `local_only` covers language models only: voice (when `OPENAI_API_KEY` is set), and web search and tracing when their flags are on, still use their own services, and `ka serve` still fetches the public OpenRouter model catalogue (`GET /api/v1/model/{id}` and `/endpoints/zdr`: no key, no chat data, in every mode; [catalogue](models/catalogue.md)). Page summaries, which tools build themselves, go through `adapter_for`, so they follow the same route. In the loop cost cap an unlisted local model counts at the dearest listed price, so list it at 0 under `prices`. Calls to a loopback address ignore proxy variables. Ollama cuts a prompt longer than its context window without an error; raise `OLLAMA_CONTEXT_LENGTH` on the Ollama server.

## Prices

`prices` (model id to dollars per million input and output tokens) lets the loop cost cap count calls whose provider reports no cost (OpenAI, Ollama). A model not listed counts at the dearest listed price; with no prices the cap sees only reported costs (`estimate_cost`, `server/loops/runner.py`).

## Spend caps

`daily_model_calls` (default 500) caps model calls per account per server day. `DailyLimitAdapter` (`server/usage.py`) wraps every adapter made for an account (chat, the page summariser, loops, intake, category suggestions) and counts in the `model_usage` table with one `insert ... on conflict ... where calls < cap`, so the check and the count are one statement across threads and restarts. Calls, not dollars, because OpenAI reports no cost and `prices` may be empty. `max_output_tokens` per model (default 8000, reasoning tokens included) caps one reply unless the effort's budget is larger (8000 up to low, 16000 medium, 40000 high, 64000 xhigh and max, capped at the model's own limit; see [models](models/index.md)); it goes out as `max_completion_tokens` to OpenAI, whose reasoning models refuse `max_tokens`, and as `max_tokens` to OpenRouter and Ollama.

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
| OpenAI model with `reasoning` other than `off` | `ConfigError`: "provider openai takes reasoning: off only; use OpenRouter for more" |
| `models.grading` from the same family as `models.chat` | `ConfigError`: different family needed |
| A job needs `grading` and none is set | `ConfigError: no models.grading in config.yaml` |
| API key missing when a model is called | `AdapterError: OPENAI_API_KEY not set` goes to the log; the chat shows "The chat model is not set up. Check the server settings." |
| `.env` missing | ignored; keys must then be exported in the shell |

Source: `server/config.py`, `server/env.py`, `config.example.yaml`

Interview questions: [config.interview.md](interview/config.interview.md)
