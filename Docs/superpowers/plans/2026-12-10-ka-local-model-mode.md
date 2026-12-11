# Local Model Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ka serve` boots in `vendor`, `local_first` or `local_only` model mode, finds a local model server by itself, falls back to vendor models in `local_first`, and shows the routing in Settings.

**Architecture:** A new `model_mode` key in `Config`, behind flag `local_models`. At boot, `server/agent/routing.py` probes local servers (`local_detect.py`), picks the local model, and builds one adapter factory per job: unchanged (`vendor`), `FallbackAdapter(local, vendor)` (`local_first`) or local only (`local_only`). A `RoutingStatus` object records the mode, detection result and fallback counts; `/api/settings` returns it and the Settings page shows it.

**Tech Stack:** Python 3.13, FastAPI, pydantic, httpx, openai client; React + TanStack Query UI.

**Spec:** `Docs/superpowers/specs/2026-12-10-local-model-mode-design.md`

## Global Constraints

- Flag `local_models`, default off. `model_mode` other than `vendor` with the flag off is a `ConfigError`.
- `model_mode: vendor | local_first | local_only`, default `vendor`. `vendor` must behave exactly as today.
- Probes: `http://localhost:11434/v1` (Ollama), `http://localhost:1234/v1` (LM Studio), `http://localhost:8080/v1` (llama.cpp); `GET <base>/models`; 0.5 s timeout; skip any probe whose port equals Ka's port.
- `local_first`: local adapter `max_tries=1`; any `AdapterError` from local goes to the vendor adapter.
- `local_only`, no `models.local`, nothing detected: boot fails with `no local model server found; start one or set models.local`.
- The eval judge (`grading`) and voice are never routed locally.
- Never put API keys or raw provider messages in `RoutingStatus` reasons: reasons are `AdapterError` text only (already safe).
- When a flow changes, update its `context/flows/` doc in the same commit (AGENTS.md). Tests: one per risky behaviour.

## Review Focus

1. Local server up at boot, killed later: `local_first` keeps answering via vendor; `local_only` shows the `AdapterError` message in chat. Test: Task 3 `test_fallback_on_local_error`, Task 4 `test_local_only_has_no_fallback`.
2. Local model without tool support returns HTTP 400: must become `AdapterError` and fall back. Test: Task 3 `test_bad_request_falls_back`.
3. `models.local` set but its server is not running at boot (`local_first`): Ka still boots and still tries local on each call. Test: Task 4 `test_configured_local_used_without_detection`.
4. `local_only` with no vendor key in `.env`: boot must not demand `OPENAI_API_KEY`/`OPENROUTER_API_KEY`. Test: Task 4 `test_local_only_needs_no_vendor_key`.
5. Another app answering on a probed port with non-JSON or a non-OpenAI shape: detection skips it, no crash. Test: Task 2 `test_bad_reply_is_skipped`.

---

### Task 1: Config key and flag

**Files:**
- Modify: `server/config.py` (`Config`, add `ModelMode`)
- Modify: `server/flags.py` (`FLAGS`)
- Modify: `config.example.yaml`
- Test: `tests/test_config.py`
- Docs: `context/flows/config.md` (new "Local model mode" section), `context/flows/flags.md` (flag list)

**Interfaces:**
- Produces: `ModelMode = Literal["vendor", "local_first", "local_only"]` in `server/config.py`; `Config.model_mode: ModelMode = "vendor"`; flag name `"local_models"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_model_mode_needs_flag(tmp_path):
    with pytest.raises(ConfigError, match="local_models"):
        load_config(write(tmp_path, {"data_repo": str(tmp_path), "model_mode": "local_first"}))

def test_model_mode_defaults_to_vendor(tmp_path):
    assert load_config(write(tmp_path, {"data_repo": str(tmp_path)})).model_mode == "vendor"
```

`tests/test_config.py` has no shared writer: add `write(tmp_path, raw: dict) -> Path` at the top (dump with `ruamel.yaml`, return the path) and use it here only.

- [ ] **Step 2: Run** `uv run pytest tests/test_config.py -k model_mode -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** Add `FlagInfo("Local model mode: try models running on this machine (experiment)")` as `local_models`. Add `model_mode` to `Config` and a `model_validator(mode="after")` raising `ValueError("model_mode local_first needs flag local_models")` (mode name interpolated) when mode is not `vendor` and the flag is off. In `config.example.yaml` add `local_models: false` under flags and, after `models`, `model_mode: vendor  # vendor | local_first | local_only (flag local_models); ka serve --mode overrides`. Uncomment-ready line for `models.local` stays as is but add `base_url` to its comment example.

- [ ] **Step 4: Run** `uv run pytest tests/test_config.py -v`. Expected: PASS.

- [ ] **Step 5: Update docs** (`flows/config.md` section: keys, modes, detection, fallback; `flows/flags.md` list) and commit `feat: model_mode config key behind flag local_models`.

---

### Task 2: Local server detection

**Files:**
- Create: `server/agent/local_detect.py`
- Test: `tests/agent/test_local_detect.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class LocalServer: name: str; base_url: str; models: tuple[str, ...]`
  - `PROBES: tuple[tuple[str, str], ...] = (("ollama", "http://localhost:11434/v1"), ("lmstudio", "http://localhost:1234/v1"), ("llamacpp", "http://localhost:8080/v1"))`
  - `def detect_local(skip_port: int | None = None, get: Callable[[str], httpx.Response] | None = None) -> list[LocalServer]` — probes in `PROBES` order, returns servers that answered with at least one model. `get` defaults to `httpx.get(url, timeout=0.5)`.
  - `def probe(base_url: str, get=None) -> LocalServer | None` — one base URL (used by Task 4 for `models.local.base_url`).

- [ ] **Step 1: Write the failing tests**

```python
def fake_get(answers):  # url -> json body, or Exception
    def get(url):
        a = answers.get(url, httpx.ConnectError("down"))
        if isinstance(a, Exception):
            raise a
        return httpx.Response(200, json=a, request=httpx.Request("GET", url))
    return get

def test_finds_ollama_models():
    get = fake_get({"http://localhost:11434/v1/models": {"data": [{"id": "qwen3:8b"}]}})
    assert detect_local(get=get) == [LocalServer("ollama", "http://localhost:11434/v1", ("qwen3:8b",))]

def test_bad_reply_is_skipped():
    def get(url):
        return httpx.Response(200, text="<html>", request=httpx.Request("GET", url))
    assert detect_local(get=get) == []

def test_skips_own_port():
    calls = []
    detect_local(skip_port=8080, get=lambda u: calls.append(u) or (_ for _ in ()).throw(httpx.ConnectError("x")))
    assert not any(":8080" in u for u in calls)
```

- [ ] **Step 2: Run** `uv run pytest tests/agent/test_local_detect.py -v`. Expected: FAIL (module missing).

- [ ] **Step 3: Implement** `probe` and `detect_local`. Treat any `httpx.HTTPError`, `ValueError` (bad JSON), non-200, or missing `data[].id` as "not found". No logging of bodies.

- [ ] **Step 4: Run** same command. Expected: PASS.

- [ ] **Step 5: Commit** `feat: detect local model servers`.

---

### Task 3: Fallback adapter

**Files:**
- Create: `server/agent/adapters/fallback.py`
- Modify: `server/agent/adapters/__init__.py` (export `FallbackAdapter`)
- Modify: `server/agent/adapters/openai_compat.py` (`build_adapter(cfg, env=..., max_tries: int = 3)` passes `max_tries` through)
- Test: `tests/agent/adapters/test_fallback.py`

**Interfaces:**
- Produces:
  - `class FallbackAdapter: def __init__(self, primary: Adapter, backup: Adapter, on_fallback: Callable[[str], None]) -> None; def complete(self, messages, tools) -> Reply`; attribute `model: str` = primary's `model` (so `TracedAdapter` labels it).
  - `build_adapter(cfg: ModelConfig, env=os.environ, max_tries: int = 3)`.

- [ ] **Step 1: Write the failing tests**

```python
class Boom:
    model = "local"
    def complete(self, m, t):
        raise AdapterError("model unavailable after retries")

def test_fallback_on_local_error():
    seen = []
    a = FallbackAdapter(Boom(), FakeAdapter([Reply(text="vendor")]), seen.append)
    assert a.complete([], []).text == "vendor"
    assert seen == ["model unavailable after retries"]

def test_bad_request_falls_back():
    bad = openai.BadRequestError("no tools", response=httpx.Response(400, request=REQ), body=None)
    local = OpenAICompatAdapter("m", "http://x", "k", client=FakeClient([bad]), max_tries=1)
    a = FallbackAdapter(local, FakeAdapter([Reply(text="vendor")]), lambda r: None)
    assert a.complete([], []).text == "vendor"
```

Check `FakeAdapter`'s constructor in `server/agent/adapters/fake.py` and match it. Reuse `FakeClient`/`REQ` from `test_openai_compat.py` (import or copy).

- [ ] **Step 2: Run** `uv run pytest tests/agent/adapters/test_fallback.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** Catch only `AdapterError` from primary; call `on_fallback(str(e))`; return `backup.complete(...)`. Backup errors propagate unchanged. Add `max_tries` passthrough to all three branches of `build_adapter`.

- [ ] **Step 4: Run** `uv run pytest tests/agent/adapters -v`. Expected: PASS.

- [ ] **Step 5: Commit** `feat: fallback adapter, local first then vendor`.

---

### Task 4: Routing at boot

**Files:**
- Create: `server/agent/routing.py`
- Test: `tests/agent/test_routing.py`
- Docs: `context/flows/config.md` (worked example of boot routing), add `server/agent/routing.py`, `server/agent/local_detect.py`, `server/agent/adapters/fallback.py` to the config row in `context/index.md`

**Interfaces:**
- Consumes: `detect_local`, `probe`, `LocalServer` (Task 2); `FallbackAdapter`, `build_adapter(..., max_tries)` (Task 3); `Config.model_mode`, `JOB_CATEGORY` (Task 1, existing).
- Produces:
  - `class RoutingStatus` (thread-safe via `threading.Lock`): fields `mode: ModelMode`, `local_model: str | None`, `local_url: str | None`, `detected: list[LocalServer]`; `def record_fallback(self, job: str, reason: str) -> None`; `def as_dict(self) -> dict` returning `{"mode", "local": {"model", "base_url"} | None, "detected": [{"name", "base_url", "models"}], "fallbacks": {job: {"count": int, "last_reason": str}}}`.
  - `def build_job_factories(cfg: Config, mode: ModelMode, port: int, detect=detect_local, env=os.environ) -> tuple[dict[str, Callable[[], Adapter]], RoutingStatus]` — keys are every `JOB_CATEGORY` job except `eval_judge`. Raises `ConfigError` for the `local_only` no-server case (exact text in Global Constraints). Calls `build_adapter` once per factory at build time for vendor models (keeps today's "fail at boot if a key is missing"), except in `local_only`, where no vendor adapter is built.
  - Local `ModelConfig`: `cfg.models["local"]` if set (detection still runs, for Settings); else `ModelConfig(provider="ollama", model=server.models[0], base_url=server.base_url)` from the first detected server. In `local_first` with neither: `log.warning(...)`, return vendor factories, `local=None`.

- [ ] **Step 1: Write the failing tests**

```python
def test_vendor_mode_is_unchanged(cfg):          # mode vendor: detect never called, factories build vendor adapters
def test_local_first_wraps_every_job(cfg):       # detected ollama -> each factory() is FallbackAdapter; status.local_model == "qwen3:8b"
def test_local_first_records_fallback(cfg):      # primary raises -> status.as_dict()["fallbacks"]["chat"]["count"] == 1
def test_local_only_has_no_fallback(cfg):        # factory() is not FallbackAdapter; .model == "qwen3:8b"
def test_local_only_needs_no_vendor_key(cfg):    # env={} -> no AdapterError
def test_local_only_without_server_fails(cfg):   # detect -> [] and no models.local -> ConfigError match "no local model server found"
def test_configured_local_used_without_detection(cfg):  # models.local set, detect -> [] , local_first -> FallbackAdapter with primary.model == models.local.model
```

Write each with a fake `detect` returning `[LocalServer("ollama", "http://localhost:11434/v1", ("qwen3:8b",))]` or `[]`, and `env={"OPENROUTER_API_KEY": "k", "OPENAI_API_KEY": "k"}` except where stated. For the fallback-record test, monkeypatch the local adapter's `complete` to raise `AdapterError`.

- [ ] **Step 2: Run** `uv run pytest tests/agent/test_routing.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement** `RoutingStatus` and `build_job_factories`. Local adapter in `local_first` uses `max_tries=1`; in `local_only` the default 3. `on_fallback` is `lambda reason, job=job: status.record_fallback(job, reason)`, and `log.info("job %s fell back to vendor: %s", job, reason)`.

- [ ] **Step 4: Run** same command. Expected: PASS.

- [ ] **Step 5: Docs and commit** `feat: build job adapters from model_mode at boot`.

---

### Task 5: Wire `ka serve` and `/api/settings`

**Files:**
- Modify: `server/cli.py` (`_serve`, serve parser near line 497)
- Modify: `server/api/app.py` (`create_app` gains `routing: RoutingStatus | None = None`; stores `app.state.routing`)
- Modify: `server/api/settings.py` (adds `"routing"` key)
- Test: `tests/api/test_app.py`, `tests/test_cli.py`
- Docs: `context/flows/settings.md`

**Interfaces:**
- Consumes: `build_job_factories`, `RoutingStatus` (Task 4).
- Produces: `/api/settings` JSON gains `routing: RoutingStatus.as_dict() | null`. `ka serve` always passes a status (`mode: "vendor"` in vendor mode); `null` only when `create_app` got none, as in existing tests.

- [ ] **Step 1: Write the failing tests**

```python
def test_settings_shows_routing(make_client):      # create_app(..., routing=status with a fallback) -> json["routing"]["fallbacks"]["chat"]["count"] == 1
def test_serve_mode_flag_overrides(monkeypatch):   # parse ["serve", "--mode", "local_only"] -> args.mode == "local_only"; default None
```

Also extend `test_settings_hides_secrets` input so a recorded reason exists, and keep its no-key assertion.

- [ ] **Step 2: Run** `uv run pytest tests/api/test_app.py tests/test_cli.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** `serve.add_argument("--mode", choices=["vendor", "local_first", "local_only"])`. In `_serve`: `mode = args.mode or cfg.model_mode`; if `mode != "vendor"` and flag off, print `error: --mode needs flag local_models in config.yaml` and return 2; `factories, routing = build_job_factories(cfg, mode, args.port)` (catch `ConfigError`, print `error: ...`, return 2); replace the `by_job` block with `factories["chat"]`, `factories["nightly_extraction"]`, `factories["loops"]`, `factories["category_suggestions"]`; pass `routing=routing`. Print one boot line: `models: <mode>; local: <model> at <url>` or `models: vendor`. Keep the `"chat" not in cfg.models` check only when `mode != "local_only"`.

- [ ] **Step 4: Run** `uv run pytest -q` (whole suite) and `uv run ruff check .`. Expected: all pass, no lint errors.

- [ ] **Step 5: Docs and commit** `feat: ka serve --mode and routing in settings`.

---

### Task 6: Settings UI

**Files:**
- Modify: `ui/src/lib/api.ts` (`Settings` type)
- Modify: `ui/src/features/settings/SettingsPage.tsx` (Models section)
- Docs: `context/flows/settings.md` (UI paragraph)

**Interfaces:**
- Consumes: `/api/settings` `routing` shape from Task 4 `as_dict`.
- Produces: `Settings.routing: Routing | null`, where `type Routing = { mode: 'vendor' | 'local_first' | 'local_only'; local: { model: string; base_url: string } | null; detected: { name: string; base_url: string; models: string[] }[]; fallbacks: Record<string, { count: number; last_reason: string }> }`.

- [ ] **Step 1: Implement.** In the Models section, when `routing` is set and `mode !== 'vendor'`: a row "Mode" with `Local first` / `Local only`; a row "Local model" with `model` and `base_url` (or "none found"); one row per detected server (`name`, model count); one row per job in `fallbacks` with `count` and `last_reason`. Add the note "Set in config.yaml or ka serve --mode", matching the Features note. Reuse the existing `Model` and `srow` components; no new styles.

- [ ] **Step 2: Run** `cd ui && npm run lint && npx vitest run && npm run build`. Expected: all pass.

- [ ] **Step 3: Manual check.** Start Ollama with any small model, set `flags.local_models: true`, run `uv run ka serve --mode local_first`, open Settings: mode, model and Ollama row show. Stop Ollama, send one chat message: reply arrives, Settings shows `chat` fallback count 1.

- [ ] **Step 4: Commit** `feat: show model routing in settings`.
