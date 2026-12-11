# Local model mode design (2026-12-10)

## Intent

The owner wants to experiment with models running on the same machine as Ka (Ollama, LM Studio, llama.cpp). This is an experiment, not a first-class feature. Whoever edits `config.yaml` and starts `ka serve` is the admin; there is no admin role in the app.

## Goals

- One boot-level setting picks how `ka serve` uses models: `vendor` (today), `local_first` or `local_only`.
- `local_first`: every job tries the local model, and on any failure (server down, timeout, bad request such as no tool support) the same call goes to the vendor model configured today.
- `local_only` (strict): only the local model is called; a failure reaches the user as the normal `AdapterError` message. Vendor keys are not needed.
- Ka finds a running local server by itself at boot, and uses its first listed model when `models.local` is not set.
- Settings shows the mode, the local server and model in use, what was detected, and how many calls fell back per job, with the last reason.

## Non-goals

- Switching mode while Ka runs, or from the UI. Settings is read-only, as it is for flags.
- An admin role.
- A local model per task category. One local model serves every job.
- Mode for CLI commands other than `ka serve` (`ka chat --local` and `ka extract --local` stay as they are).
- Keeping private (finance) chats local in `local_first`. They fall back like any chat; use `local_only` for that.
- Local grading (the eval judge stays vendor) and local voice transcription.

## Anti-goals

- `vendor` mode behaving in any way differently from today.
- A local outage in `local_first` stopping a chat.
- An API key, or a provider's raw error text, shown in Settings or logs.

## Constraints

- Flag `local_models`, default off; any mode other than `vendor` with the flag off is a `ConfigError`.
- `model_mode` lives in `config.yaml`; `ka serve --mode` overrides it for one run.
- Adapters are built once at boot (`server/cli.py` `_serve`); this design keeps that.
- Detection never probes Ka's own port.

## Approaches

| | What | Trade-off |
|---|---|---|
| **A (picked)** | `model_mode` key plus existing `models.local`; boot wraps each job adapter in a fallback chain or swaps it for the local one; boot-time detection; read-only Settings. | Smallest change; one local model for every job. |
| B | A local model per category (`models.local.chat`, ...). | Finer control; more config than an experiment needs. |
| C | No mode: hand-edit `provider: ollama` into each category. | No code, but no fallback, detection or UI. |

Picked A because one line flips the experiment on and off, and nothing else in Ka changes.

## Decided

- Probes, each with a 0.5 s timeout, `GET <base>/models`: Ollama `http://localhost:11434/v1`, LM Studio `http://localhost:1234/v1`, llama.cpp `http://localhost:8080/v1`. Any port equal to Ka's own is skipped.
- Local model: `models.local` when set (it is tried even if not detected at boot, since it may start later); otherwise the first model of the first detected server.
- `local_first` with no `models.local` and nothing detected: boot warns and runs vendor-only. `local_only` in the same case: boot fails with `no local model server found; start one or set models.local`.
- In `local_first` the local adapter makes one try (`max_tries=1`) so a dead server falls back fast.
- Fallback counters are in memory, reset on restart.

## Left to the builder

- Exact wording and layout of the Settings rows, within the existing Settings style.
