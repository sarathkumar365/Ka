# Flow: feature flags

**Summary.** Every in-progress feature sits behind a flag in `config.yaml`, default off. `server/flags.py` holds the one list of known flags (`FLAGS`) and the one check (`is_on`); config loading rejects any flag name not in that list, so a typo stops startup instead of silently leaving a feature off. Auth and toolkits are part of the system and have no flag.

```mermaid
flowchart LR
    Y[config.yaml flags] -->|Config validator: names in FLAGS| C[Config]
    C --> I[is_on cfg, name]
    I --> T[tool and toolkit visibility]
    I --> R[API routes: is_on at the top]
    I --> X[tracing setup]
    I --> S[/api/settings flag_info]
```

## Worked example

`web_search: true` in `config.yaml`. `load_config` builds `Config`; `_known_flags` checks every name against `FLAGS`. When the loop lists tools, `visible_tools` keeps `web_search` and `fetch_page` because their `Tool.flag` is on. Turn it off and they leave the specs on the next model call, even in an open chat. A flag hides a whole route by an `is_on` check at its top (`api/google.py`). `/api/settings` returns `flag_info` (name, description, on) so Settings can show them; flags are changed in the file, not in the UI.

## Gate points

| Gate | Where |
|---|---|
| Tool visible to the model | `Tool.flag`, `Manifest.flag` via `visible_tools` / `available` |
| API route answers | `is_on` at the top of the handler (`google`) |
| Tracing exporter | `server/tracing.py` `setup_tracing` |
| CLI command allowed | `server/cli.py` |
| Sign-up after the first account | `open_signup`, checked in `server/api/auth.py` `_signup_open` |
| Chat replies stream | `streaming`, checked in `server/api/chat.py` `work` (passes `stream` to `run_turn`); the browser has one path for both |

## Why this way

- **One list, checked at load.** A misspelt flag is an error, not a silent "off".
- **No flag library.** Booleans in YAML plus a dict in code are enough for one operator.
- **Remove the flag when the feature is stable**, deleting its entry in `FLAGS` and every `is_on` for it. On 17 Dec nine went this way, with no `REMOVED_FLAGS` entry: `web_ui`, `intake`, `nightly_extraction`, `category_suggestions`, `loops`, `voice`, `voice_wave`, `feedback`, `attachments`. Their features are always on; loops still stop with the stop switch, and the mic shows when `OPENAI_API_KEY` is set (`voice_ready` in `/api/settings`). Six remained, and `streaming` (F-009, 20 Dec) makes seven: `google`, `tracing`, `web_search`, `movies`, `local_models`, `open_signup`, `streaming`.

## Failure cases

| Case | Result |
|---|---|
| Unknown name in `config.yaml` | `ConfigError: ... unknown flags: <name>` at startup |
| Removed flag (`private_routing`, removed 22 Nov) | `ConfigError` saying it was removed and to delete it (`REMOVED_FLAGS`) |
| `is_on(cfg, "typo")` in code | `KeyError`, caught by tests |
| Flag missing from config | off |

Source: `server/flags.py`, `server/config.py`, `server/api/settings.py`
