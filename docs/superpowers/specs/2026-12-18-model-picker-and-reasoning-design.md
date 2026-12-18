# Model picker and reasoning, per chat (design)

Date: 2026-12-18. Layer 1 of 3. Layer 2 is the chat UI fixes (copy, edit and resend, feedback
icons, one thinking ring, the large-paste error). Layer 3 is splitting the agent loop from the
harness around it. Each layer gets its own plan.

## Intent

Today nobody can tell which model answers, whether it thinks, or what happens to that thinking.
The facts, checked against OpenRouter on 2026-12-18:

- The chat model `openai/gpt-6.1-terra` thinks by default (effort `medium`). Ka pays for that
  thinking and throws it away: `OpenAICompatAdapter.complete` reads only the text and the tool
  calls, so `reasoning_details` is never stored and never sent back.
- Two fallbacks (`anthropic/claude-sonnet-5.5`, and `google/gemini-4-neon` in other categories)
  cannot turn thinking off at all. When one of them answers inside a tool loop, its thinking is
  not sent back on the next call.
- `vision` is set by hand in `config.yaml` and goes stale.
- Thinking counts against `max_output_tokens` (8000). At effort `high`, OpenRouter gives about
  80% of that budget to thinking, so answers would be cut off (`finish_reason: length`, which Ka
  turns into an error).

The owner wants to see and choose the model per chat, see whether it thinks, set how hard it
thinks where the model allows it, and have the thinking kept and sent back correctly whatever
model answers.

## Goals

1. A model picker in the chat: shows the model in use and its thinking level; lets the owner pick
   another listed model and, when the model allows it, the thinking level. The choice belongs to
   one chat.
2. What each model can do comes from OpenRouter, not from a hand-kept list.
3. Every reply's `reasoning_details` is stored with the reply and sent back on later model calls,
   in every turn, to the same model only.
4. Each model call records which model answered, the effort sent, and the reasoning token count,
   so "is it thinking?" has an answer in the traces.

## Non-goals

- Showing the thinking live (streaming). Parked; it needs the layer 3 split first.
- A picker for other jobs (extraction, grading, intake, loops). They stay config-only.
- A picker for direct OpenAI or local (Ollama) models. Only OpenRouter models are offered.
- Browsing OpenRouter's whole catalogue (475 models) from the UI.

## Anti-goals (a failure even if it works)

- A chat that breaks because a fallback model got another provider's signed thinking.
- A model in the picker that cannot call tools, or that has no zero-data-retention provider when
  the chat config asks for `zdr`.
- A cut-off answer because the thinking ate the output budget.
- A network call to OpenRouter on every chat turn just to look up capabilities.

## Constraints

- Chat runs on OpenRouter (`provider: openrouter`) with `zdr: true`, a `fallbacks` list and
  prompt caching. Keep all of that.
- One stored message format. Extra keys on a stored message must never reach a provider that
  would reject them (`expand` already removes `attachments`; the new keys get the same treatment).
- No flag (owner's decision, 2026-12-18): the picker and per-chat choice are a standard
  feature, on for every install whose chat model is on OpenRouter.
- Same-commit flow docs, one test per risky behaviour, issue tracker entries, per `AGENTS.md`.

## How OpenRouter tells us what a model can do (checked live)

- `GET https://openrouter.ai/api/v1/model/{author}/{slug}` returns one model record, no key
  needed. Fields used:
  - `reasoning`: `{mandatory, default_enabled, supported_efforts, default_effort}`. Missing for a
    model that does not think. `mandatory: true` means `none` is refused.
  - `supported_parameters`: includes `tools`, `reasoning`, `reasoning_effort`.
  - `architecture.input_modalities`: includes `image` when the model takes images.
  - `context_length`, `pricing`, `top_provider`.
- `GET https://openrouter.ai/api/v1/endpoints/zdr` lists every zero-data-retention endpoint, each
  with `model_id`, `supported_parameters` and `max_completion_tokens`.
- `GET https://openrouter.ai/api/v1/models/{author}/{slug}/endpoints` lists one model's providers.
  Not needed for v1; the ZDR list covers what Ka routes to.

Live values on 2026-12-18:

| Model | Thinks by default | Can turn off | Efforts |
|---|---|---|---|
| `openai/gpt-6.1-terra` | yes, medium | yes | max, xhigh, high, medium, low, none |
| `z-ai/glm-5.3` | yes, max | no | max, high, low |
| `anthropic/claude-sonnet-5.5` | yes, high | no | max, xhigh, high, medium, low |
| `anthropic/claude-opus-5.5` | yes, high | no | max, xhigh, high, medium, low |
| `moonshotai/kimi-k3.1-pro` | yes, max | yes | max, high, low, none |
| `google/gemini-4-neon` | yes, medium | no | xhigh, high, medium, low |

## Approaches considered

1. **Hand-kept capability list in config or a JSON file.** Rejected: it goes stale (the `vision`
   flag already has), and OpenRouter publishes the same facts.
2. **Discover everything automatically and offer the whole catalogue.** Rejected: 475 models, many
   without tools or without a ZDR provider; an unusable list.
3. **Chosen: the config names which models are offered; Ka fetches what each can do from
   OpenRouter, caches it, and builds the picker from that.**

Scope of the choice: per chat (owner's choice), defaulting to the config chat model.

## Design

### Config

- `models.chat.choices: list[str]`: extra OpenRouter model ids offered in the picker. The picker
  shows `models.chat.model` first, then the choices. Fallbacks are not offered unless listed.
- `models.chat.vision` is removed. Whether a model takes images comes from the catalogue. A
  config that still sets it fails to load with a clear message (same as any unknown key).
- `models.chat.reasoning` keeps its meaning for the default model when no chat has a choice: it
  is the default effort. Unset means the model's own default.

### Catalogue (`server/integrations/openrouter_catalog.py`, new)

- **Which models:** every OpenRouter model id named anywhere in `config.yaml`: every category's
  `model` and `fallbacks`, plus `models.chat.choices`. (The owner asked to keep the feature list
  for every model Ka uses, not only chat.)
- **What is kept:** the whole raw record from `GET /api/v1/model/{id}` for each, plus the ZDR
  endpoint entries for those ids from `GET /api/v1/endpoints/zdr`, plus `fetched_at`. Raw, so
  later features can read fields v1 does not use.
- **Where:** in memory on the app (a `Catalog` object read by the chat path), and on disk at
  `<data repo>/local/model_catalog.json` so a restart without network still has it. Not in the
  database: it is a cache of public data, not the owner's data.
- **When:** loaded from disk at `ka serve` start; refreshed from OpenRouter at start when older
  than 24 hours, then once a day by the existing scheduler. A failed refresh keeps the old copy
  and logs one warning. No copy and no network: the catalogue is empty (see below).
- **Derived capabilities** (one function, `capabilities(model_id) -> Capabilities | None`):
  - `vision`: `image` in `architecture.input_modalities`.
  - `tools`: `tools` in `supported_parameters`.
  - `efforts`: `reasoning.supported_efforts` (empty when the model has no `reasoning` object).
  - `default_effort`: `reasoning.default_effort`.
  - `can_turn_off`: `reasoning` present, `mandatory` false, and `none` in `efforts`.
  - `zdr_ok`: at least one ZDR endpoint for the id lists `tools`.
  - `max_completion_tokens`: the largest among its ZDR endpoints.
- **Offered in the picker:** listed models with `tools` true, and `zdr_ok` true when the chat
  config sets `zdr`. Others are left out with one log line naming why.
- **Empty or missing entry:** the model is still usable (it is the configured default), with no
  thinking control, `vision` false and no effort sent. The picker shows only the default model.

### Per-chat choice: store and API

- Migration: `conversations` gains `model text` and `effort text`, both null by default. Null
  means the config default.
- `GET /api/models` (new): `{default: {model, effort}, models: [{id, name,
  vision, efforts, default_effort, can_turn_off}]}`.
- `GET /api/conversations/{id}` also returns `model` and `effort`.
- `POST /api/chat` takes optional `model` and `effort`. The server checks them against the offered
  list and the model's `efforts` (422 with a plain message otherwise), stores them on the
  conversation in the same transaction as the turn claim (`Db.start_turn`), and uses them for this
  turn and later ones. A new chat with no choice stores nothing and follows the config default.
- Changing the model mid-chat is allowed; it applies from the next message.

### Model call

- The chat adapter for a turn is built from the chat `ModelConfig` with `model` and `reasoning`
  replaced by the chat's choice (`model_copy(update=...)`), then wrapped by `limited` as today.
- Effort is sent as `reasoning: {effort}` (OpenRouter's unified field). `none` is sent only when
  `can_turn_off`. No effort chosen: nothing sent, the model's default applies (today's behaviour).
- **Fallbacks and effort:** a fallback that does not list the chosen effort, or that cannot take
  images when the turn has images (the existing vision rule), is left out of the `models` list for
  that call. The chosen model never is.
- **Output budget:** `max_tokens` follows the effort so the answer keeps room:

  | Effort | `max_tokens` |
  |---|---|
  | none, low, minimal | 8000 (today's value) |
  | medium | 16000 |
  | high | 40000 |
  | xhigh, max | 64000 |

  capped at the model's `max_completion_tokens`. No effort sent: use the model's `default_effort`
  row. A `model_config.max_output_tokens` set above these wins.
- `Reply` gains `reasoning_details: list | None` and `model: str` (`resp.model`, the model that
  answered, which differs from the request when a fallback answered). `Usage` gains
  `reasoning_tokens` (`usage.completion_tokens_details.reasoning_tokens`).

### Storing and sending the thinking back

- The loop saves the assistant message with two extra keys: `model` (who answered) and, when
  present, `reasoning_details` exactly as returned.
- Building the model copy (where `expand` runs today), for every assistant message in the history,
  every turn:
  - keep `reasoning_details` only when that message's `model` equals the model this call asks for
    first (the chat's chosen model);
  - always drop the `model` key.
  So thinking from a fallback, or from a model the owner switched away from, is never sent to a
  different model. Messages stored before this change have no `model` key and send nothing back.
- Thinking is never shown in the UI in v1 and never sent to traces as content (it can contain the
  owner's data). Traces get the token count only.

### UI

- A chip above the composer: `GPT-6.1 Terra · Thinking: medium`. Tapping it opens a small sheet:
  the offered models (name, a small image icon when `vision`), and under the selected one a
  thinking row with its `efforts` as segmented buttons. `Off` appears only when `can_turn_off`.
  The thinking row is hidden when the model has no `efforts`.
- The choice is local until the next send, which carries `model` and `effort`. Opening a chat
  shows its stored choice.
- Disabled while a turn runs.

### Error messages in the UI (owner's addition)

Any error the UI shows must be readable. Today a failed body check reaches the chat as
`[object Object]` (`ui/src/lib/stream.ts` runs `String(detail)` on FastAPI's list form).

- One helper turns any failure into display text: a server `detail` string from a 4xx answer is
  shown as is (those are written for the owner, e.g. "This message was already sent."); a list
  `detail` shows its first `msg`; anything else (5xx, unknown shape, a thrown non-Error, a parse
  failure) shows `Something went wrong. Try again.`; a network failure shows `Connection lost.`
- Every place that shows an error uses it: the chat stream, `ApiError`, mutations and the
  dictation and upload paths. No raw `err.message`, `String(x)` or JSON reaches the screen.
- The 8,000-character limit on chat text gets an owner-facing message: `That message is too
  long (8,000 characters at most). Attach it as a file instead.` (Turning a long paste into an
  attachment stays in layer 2.)

### Tracing and docs

- Each model-call trace span records `model` (answered), `requested_model`, `effort` and
  `reasoning_tokens`.
- Flow docs: a new `context/flows/models.md` (catalogue, picker, effort, send-back); `chat/index.md`
  and `attachments` (vision source) updated; `context/index.md` gets the new row.
- Tracker: KA-034 is closed by this work's send-back part or re-scoped; new issues for the large
  paste error and the `[object Object]` message go to layer 2.

## Success bars (each measured, not judged)

1. **Send-back, offline test:** with a fake adapter returning `reasoning_details` and
   `model: "x"`, the second model call of a two-tool turn contains them; after the chat switches
   to model `y`, the next call contains none. Pass: both asserts.
2. **Send-back, live:** one real chat on `openai/gpt-6.1-terra` with two tool calls. Pass: the
   trace shows `reasoning_tokens > 0` on both calls and the second request body carries the first
   reply's `reasoning_details`. If OpenRouter returns no `reasoning_details` for this model, stop
   and report; do not build around it.
3. **Offline restart:** with `model_catalog.json` present and no network, `ka serve` starts and
   `GET /api/models` returns the same list as before. Pass: identical JSON.
4. **Budget:** at effort `high`, a reply that needs about 2000 visible tokens finishes with
   `finish_reason: stop`. Pass: one live call.
5. **Picker rules:** for each model in the live table above, `GET /api/models` shows `Off` exactly
   when the table says "Can turn off: yes". Pass: a test over recorded catalogue fixtures.

## Decisions after the builder check (author's calls, owner may veto)

1. **A fallback can receive the chosen model's thinking in the same request.** OpenRouter sends
   one body down the `models` list, so when the chosen model fails and a fallback answers, the
   fallback sees the chosen model's `reasoning_details`. OpenRouter's docs say `reasoning_details`
   works across OpenAI and Anthropic models, so keep fallbacks and keep the thinking. Guard: when a
   call that carries `reasoning_details` fails with a non-retryable error, the adapter retries it
   once with every `reasoning_details` stripped. A reply whose `model` differs from the chosen
   model is stored under the model that answered, so its own thinking is never sent to the chosen
   model later.
2. **Choices follow the grader-family rule.** `models.chat.choices` is checked like the chat model:
   a choice from the grading model's family fails config load. With today's config that excludes
   Kimi (the grading model), not Gemini (a grading fallback, so a warning only, as for chat
   fallbacks today).
3. **Effort words.** `ModelConfig.reasoning` widens to OpenRouter's set: `none`, `minimal`, `low`,
   `medium`, `high`, `xhigh`, `max`. `off` stays accepted and means `none`, so existing configs
   and the other categories keep working. The direct OpenAI path (`reasoning_effort`, the
   `effort_refused` retry) is unchanged.
4. **A stored choice that is no longer valid** (model dropped from `choices`, missing from the
   catalogue or failing the ZDR check, or an effort the model no longer lists): the turn quietly
   uses the config default for that part, and `GET /api/conversations/{id}` returns the effective
   choice, not the raw one. When the owner switches model in the picker, the effort resets to the
   new model's default.
5. **Local modes.** With `model_mode` `local_first` or `local_only`, the picker is hidden and
   `model`/`effort` in requests are ignored. The vendor adapter inside `local_first` uses the
   config chat model. Nothing chosen in the UI can send a local-only chat to a vendor.
6. **Cost.** The daily cap counts calls, not money, and stays as is. Each model-call trace also
   records OpenRouter's `cost` (already read into `Usage.cost_usd`). A money cap is not in v1.
7. **Catalogue gaps and refresh.** A configured id that OpenRouter answers 404 for logs one
   warning at start, is shown by `ka check`, and is left out of the picker (the default model
   stays usable, as in "Empty or missing entry"). The daily refresh is a server-wide asyncio task
   started by `ka serve`, not a per-user scheduler job: the catalogue is shared by all accounts.
8. **Every loop caller stores the keys.** `model` and `reasoning_details` are stored on assistant
   messages for every caller of the loop (chat, loops, `ka chat`). `Reply.model` is optional
   (default empty string); an empty `model` sends no thinking back. The fake adapter needs no
   change.

## Left to the builder

- Module and function names beyond those named here; how the scheduler job is registered.
- The sheet's exact look within the existing design tokens.
- Whether the catalogue fetch runs the per-model calls in parallel.
- Test fixtures: record the live JSON for the six models above into `tests/fixtures/`.
