# Model picker and reasoning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-chat model and thinking-level choice from a picker, with model capabilities read from OpenRouter, every reply's thinking stored and sent back to the same model, and readable UI errors everywhere.

**Architecture:** A catalogue module fetches and caches OpenRouter model records and derives capabilities. The chat path resolves a per-chat `ModelChoice` (stored on `conversations`) into an adapter built from the chat `ModelConfig`. The adapter returns `reasoning_details` and the answering model; the loop stores both on the assistant message, and the model copy keeps thinking only for messages from the model being called.

**Tech Stack:** Python 3 / FastAPI / SQLite / openai SDK against OpenRouter; React + TypeScript + Vitest.

**Spec:** `docs/superpowers/specs/2026-12-18-model-picker-and-reasoning-design.md`

## Global Constraints

- No feature flag for any of this (owner, 2026-12-18).
- Only OpenRouter models appear in the picker; with `model_mode` other than `vendor` the picker is hidden and `model`/`effort` in requests are ignored.
- Effort words: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`; config `off` means `none`.
- Output budget by effort: none/low/minimal 8000; medium 16000; high 40000; xhigh/max 64000; capped at the model's `max_completion_tokens`; a configured `max_output_tokens` above the table wins; no effort sent uses the model's `default_effort` row.
- Catalogue file: `<data repo>/local/model_catalog.json`; refreshed at start when older than 24 hours, then every 24 hours.
- Thinking content never goes to the UI or to traces; traces get `reasoning_tokens` only.
- UI error copy, exact: unknown failure `Something went wrong. Try again.`; network failure `Connection lost.`; chat text over limit `That message is too long (8,000 characters at most). Attach it as a file instead.`
- Root fixes only (owner, 2026-12-18): change the existing flow where the behaviour lives, never wrap it or add a side path. No shims, no special cases that bypass a flow, no leftover dead code. When a task finds the plan's approach fights an existing flow, it stops and records a ruling instead of patching around it.
- Before each task edits code, list the files and callers it affects (`AGENTS.md`), and check them against the flow docs below.
- Every task updates each flow doc it changes, in the same commit, using the `flow-docs` skill: summary, diagram, worked example and failure cases stay true. Flows this plan touches: `ask-question.md` (loop, adapters, store), `config.md` (config, routing, adapters), `chat/index.md`, `attachments/model.md`, `tracing.md`, `toolkits.md` (where it describes the loop), `voice/index.md` and `attachments/failures.md` (error copy), plus the new `models.md`. `context/index.md` gets the `models` row and updated source lists.
- Repo rules (`AGENTS.md`): flow doc in the same commit as the flow change (`flow-docs` skill); one test per risky behaviour; tracker entries with commit hashes; no personal data in fixtures.

## Review Focus

1. A chat whose stored model was removed from `choices` after a config change: the next message works on the default model, no 4xx. Test in Task 5 (`test_stale_choice_uses_default`).
2. Messages stored before this change (no `model` key) next to new ones: the model copy sends no thinking for old ones and never sends a `model` key. Test in Task 4 (`test_old_messages_without_model_send_nothing`).
3. First start with no network and no cache file: `ka serve` starts, `GET /api/models` lists only the default model with no thinking control. Test in Task 1 (`test_empty_catalogue_offers_default_only`) and Task 5.
4. A turn with an image on a chosen model without image input: image is replaced by the existing "cannot see images" line, not sent. Test in Task 6 (`test_chosen_text_model_gets_no_images`).
5. A 422 whose `detail` is a list, a 500 with HTML body, and a thrown string: each shows readable copy, never `[object Object]`. Test in Task 7 (`errorText` cases).

---

### Task 1: OpenRouter catalogue

**Files:**
- Create: `server/integrations/openrouter_catalog.py`
- Create: `tests/integrations/test_openrouter_catalog.py`
- Create: `tests/fixtures/openrouter/` (one `model_<author>_<slug>.json` per model in the spec's live table, plus `zdr.json` trimmed to those ids; record with `curl`, no keys involved)

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Capabilities: id: str; name: str; vision: bool; tools: bool; efforts: tuple[str, ...]; default_effort: str | None; can_turn_off: bool; zdr_ok: bool; max_completion_tokens: int | None`
  - `class Catalog: def __init__(self, path: Path, fetch: Callable[[str], dict | None] = http_get_json); def load(self) -> None; def refresh(self, model_ids: list[str]) -> None; def is_stale(self, now: datetime) -> bool; def capabilities(self, model_id: str) -> Capabilities | None; def raw(self, model_id: str) -> dict | None`
  - `def configured_openrouter_ids(cfg: Config) -> list[str]` (every openrouter category `model` and `fallbacks`, plus `models.chat.choices`, de-duplicated, order kept)
  - `fetch(url)` returns parsed JSON or `None` on 404; raises on network errors. URLs: `https://openrouter.ai/api/v1/model/{id}` and `https://openrouter.ai/api/v1/endpoints/zdr`.
  - File shape: `{"fetched_at": iso, "models": {id: raw_record}, "zdr": {id: [endpoint, ...]}}`.

- [ ] **Step 1: Write failing tests** in `tests/integrations/test_openrouter_catalog.py`, with `fetch` fed from the fixtures:
  - `test_capabilities_match_live_table`: for each of the six models, `can_turn_off` is True only for `openai/gpt-6.1-terra` and `moonshotai/kimi-k3.1-pro`; `efforts` equals the spec table; `vision` False only for `z-ai/glm-5.3`; `tools` True for all.
  - `test_refresh_writes_file_and_load_reads_it`: after `refresh`, a new `Catalog(path).load()` gives equal `capabilities` for every id.
  - `test_failed_refresh_keeps_old_copy`: `fetch` raising `httpx.ConnectError` leaves file and in-memory data unchanged.
  - `test_404_id_is_skipped`: `fetch` returning `None` for one id: `capabilities(id) is None`, others present.
  - `test_empty_catalogue_offers_default_only`: no file, no fetch: `capabilities(any) is None` and `is_stale(now)` True.
- [ ] **Step 2: Run** `uv run pytest tests/integrations/test_openrouter_catalog.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the module. `zdr_ok`: any ZDR endpoint for the id lists `tools`. `max_completion_tokens`: max over its ZDR endpoints, else `top_provider.max_completion_tokens`. Write the file atomically (temp file then `os.replace`). One warning log line per skipped id.
- [ ] **Step 4: Run** the same command. Expected: 5 passed.
- [ ] **Step 5: Commit** `feat(models): OpenRouter catalogue with disk cache` with a new `context/flows/models.md` (catalogue section) and its row in `context/index.md`.

### Task 2: Config: effort words and chat choices

**Files:**
- Modify: `server/config.py` (`REASONING_EFFORT`, `ModelConfig.reasoning`, `ModelConfig.vision` removed, new `choices`, family check)
- Modify: `config.example.yaml`, `scripts/setup.sh` if it writes `vision`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `Effort = Literal["none","minimal","low","medium","high","xhigh","max"]`; `ModelConfig.reasoning: Effort | Literal["off"] | None` normalised by a validator so `"off"` becomes `"none"`; `ModelConfig.choices: list[str] = []` (OpenRouter only, like `fallbacks`); `REASONING_EFFORT` keeps mapping for the direct OpenAI path with identity for the new words.

- [ ] **Step 1: Write failing tests:** `test_off_means_none` (`reasoning: off` loads as `"none"`); `test_choice_in_grader_family_is_refused` (grading `moonshotai/kimi-k3.1-pro`, `choices: ["moonshotai/kimi-k3.1-pro"]` raises `ConfigError` naming `models.chat.choices`); `test_vision_key_is_refused` (`vision: true` fails to load: extra key).
- [ ] **Step 2: Run** `uv run pytest tests/test_config.py -q`. Expected: the three new tests FAIL.
- [ ] **Step 3: Implement.** Remove every remaining `vision` read except `sees_images`, which Task 6 rewrites; until then `sees_images` returns False for a missing attribute (no crash between tasks).
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass (fix fixtures that set `vision`).
- [ ] **Step 5: Commit** `feat(config): OpenRouter effort words, chat choices; vision comes from the catalogue`, with the config section of `context/flows/models.md` and `context/flows/config.md`. Remove `vision` from the owner's private `config.yaml` only at merge time (Task 9), not in this branch.

### Task 3: Adapter: thinking, answering model, budget, fallbacks

**Files:**
- Modify: `server/agent/adapters/base.py`, `server/agent/adapters/openai_compat.py`
- Test: `tests/agent/test_openai_compat.py` (existing file for the adapter; create if absent)

**Interfaces:**
- Consumes: `Capabilities` (Task 1).
- Produces:
  - `Reply.reasoning_details: list | None = None`, `Reply.model: str = ""`; `Usage.reasoning_tokens: int = 0`.
  - `OpenAICompatAdapter.__init__(..., effort: str | None = None, capabilities: Callable[[str], Capabilities | None] = lambda _id: None)`; `reasoning` stays for the direct OpenAI path.
  - `def output_budget(effort: str | None, caps: Capabilities | None, configured: int) -> int` in `openai_compat.py`.
  - `def usable_fallbacks(fallbacks: list[str], effort: str | None, has_images: bool, capabilities) -> list[str]`.

- [ ] **Step 1: Write failing tests** with a fake OpenAI client:
  - `test_reply_carries_reasoning_and_model`: response message has `reasoning_details=[{"type":"reasoning.encrypted","data":"x"}]`, `resp.model="openai/gpt-6.1-terra"`, usage `completion_tokens_details.reasoning_tokens=12`: Reply has all three.
  - `test_effort_sent_as_reasoning_object`: effort `"high"` on openrouter sends `extra_body["reasoning"] == {"effort": "high"}` and `max_tokens == 40000`.
  - `test_budget_capped_by_model`: `output_budget("max", caps(max_completion_tokens=32000), 8000) == 32000`; `output_budget(None, caps(default_effort="medium"), 8000) == 16000`; `output_budget("low", None, 20000) == 20000`.
  - `test_fallback_without_effort_left_out`: fallbacks glm-5.3 (efforts max/high/low) and sonnet; effort `"medium"`: `extra_body["models"] == [chosen, "anthropic/claude-sonnet-5.5"]`.
  - `test_retry_without_thinking_once`: first call with any message carrying `reasoning_details` raises a 400 `BadRequestError`; second call has none of them and succeeds; a second 400 raises `AdapterError`.
  - `test_none_only_when_allowed`: effort `"none"` on a model with `can_turn_off` False sends no reasoning field.
- [ ] **Step 2: Run** `uv run pytest tests/agent/test_openai_compat.py -q`. Expected: new tests FAIL.
- [ ] **Step 3: Implement.** Read `reasoning_details` via `getattr(msg, "reasoning_details", None)` falling back to `msg.model_extra`; `resp.model` for `Reply.model`. `has_images`: any message content part of type `image_url`. Drop `max_tokens` key choice logic unchanged (`limit_key`).
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(adapter): return thinking and answering model; effort budget and fallback filter`, with the model-call section of `context/flows/models.md`, `context/flows/ask-question.md` (adapter step) and `context/flows/config.md` (adapter fields).

### Task 4: Loop stores thinking; model copy sends it to the same model only

**Files:**
- Modify: `server/agent/loop.py` (assistant message gets `model`, `reasoning_details`), `server/agent/context.py` (new filter)
- Test: `tests/agent/test_loop_reasoning.py`

**Interfaces:**
- Consumes: `Reply.reasoning_details`, `Reply.model` (Task 3).
- Produces: `def thinking_for(messages: list[dict], model: str) -> list[dict]` in `context.py`: returns copies; every message loses `model`; assistant messages keep `reasoning_details` only when their `model == model` and `model` is non-empty. `_turn` gains `call_model: str = ""` (the model asked first), applied after `expand`.

- [ ] **Step 1: Write failing tests** (fake adapter returning scripted Replies, recording the messages it receives):
  - `test_second_call_gets_first_calls_thinking`: two tool calls then answer, all `model="m1"` with distinct `reasoning_details`: call 2 sees call 1's, call 3 sees both; no message sent has a `model` key.
  - `test_switched_model_gets_none`: a second turn with `call_model="m2"`: no `reasoning_details` in any message sent.
  - `test_fallback_reply_not_sent_to_chosen`: a step answered with `model="fb"`: later calls with `call_model="m1"` do not contain its thinking.
  - `test_old_messages_without_model_send_nothing`: stored history without `model` keys plus one new: only the new one's thinking goes out.
  - `test_thinking_stored_on_message`: `db.messages(conv)` assistant rows hold `model` and `reasoning_details`.
- [ ] **Step 2: Run** `uv run pytest tests/agent/test_loop_reasoning.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Store `model` always (even empty) and `reasoning_details` only when present. `run_turn` passes `call_model` through; chat passes the chosen model (Task 6); other callers pass `adapter.model` when it has one.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `fix(loop): keep each reply's thinking and send it back to the same model` with the send-back section of `context/flows/models.md`, `context/flows/ask-question.md` (what is stored and what the model copy holds), `context/flows/toolkits.md` if it describes the stored assistant message, `context/flows/chat/index.md`, and KA-034 updated in `context/issues/tracker.md` (send-back part fixed, this commit).

### Task 5: Per-chat choice: store, validation and API

**Files:**
- Modify: `server/store/migrations.py` (`_m8_chat_model`), `server/store/db.py`, `server/api/chat.py`, `server/api/conversations.py`
- Create: `server/api/models.py` (router registered in `server/api/app.py`)
- Test: `tests/api/test_models_api.py`, `tests/store/test_chat_choice.py`

**Interfaces:**
- Consumes: `Catalog.capabilities` (Task 1), `ModelConfig.choices` (Task 2).
- Produces:
  - Migration 8: `conversations.model text`, `conversations.effort text`.
  - `@dataclass(frozen=True) class ModelChoice: model: str | None; effort: str | None` in `server/agent/routing.py`.
  - `Db.start_turn(..., choice: ModelChoice | None = None)` writes the choice in the same transaction when not None; `Db.chat_choice(conv_id) -> ModelChoice`.
  - `def offered_models(cfg: Config, catalog: Catalog) -> list[Capabilities]` and `def effective_choice(cfg, catalog, stored: ModelChoice) -> ModelChoice` in `server/api/models.py` (stale model or effort becomes None = default).
  - `GET /api/models` → `{"default": {"model", "effort"}, "models": [{"id","name","vision","efforts","default_effort","can_turn_off"}], "enabled": bool}`; `enabled` False when chat provider is not openrouter or `model_mode != "vendor"` (then `models` holds only the default).
  - `ChatBody.model: str | None`, `ChatBody.effort: Effort | None`; 422 `"That model is not offered."` / `"That model does not take this thinking level."`; ignored when `enabled` is False.
  - `GET /api/conversations/{id}` adds `"model"` and `"effort"` (effective).
  - `ChatBody.text` limit message: `That message is too long (8,000 characters at most). Attach it as a file instead.`

- [ ] **Step 1: Write failing tests:** `test_choice_saved_with_turn`; `test_unknown_model_422`; `test_effort_not_listed_422`; `test_stale_choice_uses_default` (stored model no longer in `choices`: conversation GET returns `model: null`, chat runs); `test_local_mode_ignores_choice`; `test_models_list_off_only_when_allowed` (fixtures: `Off` i.e. `can_turn_off` True only for terra and kimi); `test_too_long_text_message` (9000 chars → 422 detail list whose first `msg` is the exact copy).
- [ ] **Step 2: Run** `uv run pytest tests/api/test_models_api.py tests/store/test_chat_choice.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** The app holds one `Catalog` on `app.state.catalog` (Task 6 starts its refresh). Validation order: enabled → model offered → effort listed.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(models): per-chat model and thinking choice, stored and validated` with the API section of `context/flows/models.md`, `context/flows/chat/index.md` and `context/flows/ask-question.md` (turn claim stores the choice).

### Task 6: Wiring: chosen adapter, images, catalogue refresh, traces

**Files:**
- Modify: `server/agent/routing.py` (`adapter_for(..., choice: ModelChoice | None = None)`, factories accept `choice`), `server/tracing.py` (`traced_factory` passes kwargs; new span attributes), `server/api/chat.py`, `server/api/app.py` (lifespan starts refresh task), `server/attachments/expand.py` (`sees_images(cfg, model, catalog)`), `server/cli.py` (`ka check` lists configured ids missing from the catalogue)
- Test: `tests/agent/test_routing_choice.py`, `tests/attachments/test_expand.py`, `tests/test_tracing.py`

**Interfaces:**
- Consumes: Tasks 1-5.
- Produces: vendor chat adapter = `build_adapter(cfg.model_for("chat").model_copy(update={"model": choice.model or default, "reasoning": choice.effort or default}), env, capabilities=catalog.capabilities)`; local modes ignore `choice`. Chat calls `state.adapter_factory(choice=choice)` only when the choice is not empty, so existing no-argument test factories keep working. Span attributes: `ka.requested_model`, `ka.effort`, `gen_ai.usage.reasoning_tokens`; `gen_ai.response.model` from `Reply.model`.

- [ ] **Step 1: Write failing tests:** `test_choice_builds_chosen_model` (vendor mode: adapter `.model == "anthropic/claude-opus-5.5"`, effort `"low"`); `test_local_mode_ignores_choice`; `test_chosen_text_model_gets_no_images` (choice `z-ai/glm-5.3`: image becomes the "cannot see images" line); `test_span_records_reasoning_tokens`; `test_refresh_task_runs_when_stale` (lifespan with a stale cache calls `refresh` once).
- [ ] **Step 2: Run** those files. Expected: FAIL.
- [ ] **Step 3: Implement.** Refresh: an asyncio task in the lifespan, `await asyncio.to_thread(catalog.refresh, ids)` when stale, then sleep 24 h in a loop; cancelled on shutdown.
- [ ] **Step 4: Run** `uv run pytest -q` and `uv run ruff check .`. Expected: all pass, clean.
- [ ] **Step 5: Commit** `feat(models): chat uses the chosen model; images and traces follow it; daily catalogue refresh` with `context/flows/models.md`, `context/flows/config.md` (routing builds the chosen adapter), `context/flows/attachments/model.md` (vision source), `context/flows/tracing.md`, and the `models` row's source list in `context/index.md`.

### Task 7: Readable UI errors everywhere

**Files:**
- Modify: `ui/src/lib/api.ts` (`errorText`), `ui/src/lib/stream.ts`, every `dispatch({ type: 'error', ... err.message ...})` and `isError` display in `ui/src/features/**`
- Test: `ui/src/lib/api.test.ts`

**Interfaces:**
- Produces: `export function errorText(err: unknown): string` and `export const GENERIC = 'Something went wrong. Try again.'`. Rules: `ApiError` with status < 500 → its `detail` (already `detailText`-parsed); `ApiError` ≥ 500 → `GENERIC`; `TypeError` from `fetch` (network) → `Connection lost.`; anything else → `GENERIC`. `stream.ts` `onopen` parses the body with `detailText` and throws `ApiError`.

- [ ] **Step 1: Write failing tests:** list detail `[{msg:'Value error, x'}]` 422 → `x`; string detail 409 → the string; 500 with HTML body → `GENERIC`; `new TypeError('Failed to fetch')` → `Connection lost.`; thrown `'boom'` string → `GENERIC`; thrown `{}` → `GENERIC`.
- [ ] **Step 2: Run** `cd ui && npx vitest run src/lib/api.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement** and replace every user-visible `err.message`, `String(...)` of an error, and raw JSON in `features/` with `errorText(err)`. Grep check: `grep -rn "err.message\|String(detail)" ui/src --include=*.tsx --include=*.ts | grep -v test` returns nothing.
- [ ] **Step 4: Run** `cd ui && npx vitest run && npx tsc -b && npm run lint`. Expected: pass, no new warnings.
- [ ] **Step 5: Commit** `fix(ui): every error shows readable copy, never a developer message`, with a new tracker issue for the `[object Object]` bug marked fixed in the same commit and the error copy in every flow doc that names a UI error (`chat/index.md`, `voice/index.md`, `attachments/failures.md`).

### Task 8: Model picker in the chat

**Files:**
- Create: `ui/src/features/chat/ModelPicker.tsx`, `ui/src/features/chat/ModelPicker.test.tsx`, `ui/src/features/chat/modelChoice.ts`
- Modify: `ui/src/lib/api.ts` (`models()`), `ui/src/lib/stream.ts` (`ChatRequest.model?`, `effort?`), `ui/src/features/chat/ChatPage.tsx`, `ui/src/styles.css`

**Interfaces:**
- Consumes: `GET /api/models`, conversation `model`/`effort` (Task 5).
- Produces: `modelChoice.ts`: `type Choice = { model: string | null; effort: string | null }`; `function chipLabel(m: ModelInfo | undefined, effort: string | null): string` (`GPT-6.1 Terra · Thinking: medium`; `· Thinking: off` for `none`; no thinking part when `efforts` empty); `function pickModel(models, id): Choice` (effort reset to that model's `default_effort`).

- [ ] **Step 1: Write failing tests:** `chipLabel` for terra/medium, terra/none (`Thinking: off`), a model with no efforts (name only); `pickModel` resets effort; `ModelPicker` renders an `Off` button only when `can_turn_off`; picker hidden when `enabled` is false; chip disabled while busy.
- [ ] **Step 2: Run** `cd ui && npx vitest run src/features/chat/ModelPicker.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement.** Chip above the composer; sheet lists models (name, image icon when `vision`), effort as segmented buttons under the selected model. Choice is local until send; send adds `model`/`effort` only when they differ from the conversation's stored choice. Opening a chat loads its choice from the conversation GET.
- [ ] **Step 4: Run** `cd ui && npx vitest run && npx tsc -b && npm run lint && npm run build`. Then check in the browser pane against a dev server: chip shows the default; picking Opus with `low` sends both on the next message; reopening the chat keeps it.
- [ ] **Step 5: Commit** `feat(chat): model and thinking picker per chat` with the UI section of `context/flows/models.md`.

### Task 9: Live checks, docs, merge prep

**Files:**
- Modify: `context/features.md` (F-007 split: send-back done, live thinking parked), `context/issues/tracker.md`, `context/flows/models.md`

- [ ] **Step 1: Live bar 2:** on a dev server with the real key, one chat on `openai/gpt-6.1-terra` that makes two tool calls. Expected: both model-call spans show `gen_ai.usage.reasoning_tokens > 0`, and a debug log of the second request body (temporary, not committed) shows the first reply's `reasoning_details`. If the first reply has no `reasoning_details`, stop and report to the owner.
- [ ] **Step 2: Live bar 4:** effort `high`, ask for an answer of about 1500 words. Expected: `finish_reason` `stop`, no "cut off" error.
- [ ] **Step 3: Offline bar 3:** start a dev server with a copied `model_catalog.json` and `HTTPS_PROXY=http://127.0.0.1:9` (no route to OpenRouter). Expected: server starts, one refresh warning in the log, and `GET /api/models` returns the same JSON as with network.
- [ ] **Step 4:** Update docs and tracker; run `uv run pytest -q`, `uv run ruff check .`, `cd ui && npx vitest run && npm run build`. Expected: all green.
- [ ] **Step 5: Commit** `docs(models): live checks, F-007 split, tracker`. At merge (owner's OK): remove `vision:` from the private `config.yaml` before restarting `ka.service`, or Ka will not start.
