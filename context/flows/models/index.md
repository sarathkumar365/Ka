# Models

Ka offers a model picker per chat, but only for what OpenRouter says a model can do. Parts: [catalogue](catalogue.md) (what each model can do, kept on disk), [choice](choice.md) (the model and thinking level saved per chat, and `GET /api/models`), [picker](picker.md) (the chip and sheet in the chat that pick them), [send-back](send-back.md) (thinking stored with each reply and sent back to the same model only) and the model call below, which turns the chosen effort into the request. Each turn of the web chat is built from that chat's effective choice: the chosen model, at the chosen effort, with images sent only if the catalogue says the model takes them. The adapter takes a `capabilities` lookup (`Catalog.capabilities`); `ka serve`, `ka chat` and `ka loops run` pass it, and with none given every model counts as unknown and nothing is filtered.

```mermaid
flowchart LR
    E[reasoning effort word] --> B[output_budget]
    K[capabilities] --> B
    E --> N{none and model cannot turn off, or no effort?}
    K --> N
    N -->|default_effort known| D[model's default_effort]
    N -->|no default| X[no reasoning field]
    N -->|otherwise| R[reasoning effort]
    D --> R
    K --> F[usable_fallbacks]
    B --> Q[request]
    R --> Q
    F --> Q
    Q -->|400 and thinking in history| S[retry once without reasoning_details]
    Q --> P[Reply: text, model, reasoning_details, reasoning_tokens]
```

## Model call (`server/agent/adapters/openai_compat.py`)

- **Effort:** `OpenAICompatAdapter.reasoning` is the effort word. OpenRouter gets `reasoning: {effort}` in `extra_body`; OpenAI itself gets the top-level `reasoning_effort` (and the old drop-and-remember on a refusal). `none` goes only to a model whose capabilities say `can_turn_off`. On OpenRouter, no effort (none chosen, none configured, or `none` refused) sends the model's catalogue `default_effort` by name: the picker shows that level, and left unasked the model may not think at all ([KA-055](../../issues/tracker.md): terra returned no thinking with no field sent). A model with no efforts, or unknown capabilities, gets no reasoning field.
- **Output budget (`output_budget`):** none, minimal, low 8000; medium 16000; high 40000; xhigh, max 64000. A configured `max_output_tokens` above that row wins. The result is capped at the model's `max_completion_tokens` when known. No effort and no default means the configured limit, unchanged. It goes out under the provider's usual key (`max_tokens`, or `max_completion_tokens` on OpenAI).
- **Fallbacks (`usable_fallbacks`):** a fallback is left out of `models` when the effort is not in its efforts (`none` also needs `can_turn_off`) or the request holds an `image_url` part and it lacks vision. A model with no efforts listed or not in the catalogue stays. No fallback left: no `models` list and no `allow_fallbacks`.
- **Reply:** `Reply.model` is the model that answered (`resp.model`, empty if absent), `Reply.reasoning_details` the opaque thinking blocks (none becomes `None`), `Usage.reasoning_tokens` comes from `completion_tokens_details`. The text of the thinking is never read.
- **Retry without thinking:** when a request carried `reasoning_details` on any message and the provider answers a 400, the call repeats once with that key removed from every message (the caller's history is not changed). A second failure is an `AdapterError` with the type and field name only.

## Worked example

Chat model `z-ai/glm-5.3` (efforts max, high, low) with fallbacks `anthropic/claude-sonnet-5.5` (efforts high, medium, low) and an image-less `example/text-only`. Effort `high` with a photo attached: `max_tokens` is 40000, `reasoning` is `{effort: high}`, and `models` is `[glm, sonnet]` only if sonnet takes images; the text-only model is dropped. The owner switches to `medium`: glm does not list it, so `reasoning` is still sent as asked, but sonnet stays a fallback and the budget is 16000. The reply's `model` says which one answered.

## Failure cases

| Case | Result |
|---|---|
| Effort `none`, model cannot turn off | Its `default_effort` is sent instead (none listed: no reasoning field) |
| No effort chosen or configured | The model's `default_effort` is sent and sets the budget; fallbacks that lack it are left out |
| Every fallback filtered out | Single-model request, no provider fallback flags |
| 400 after earlier turns carried `reasoning_details` | One retry without them; a second 400 fails with the safe message |
| 400 with no thinking in the request | Fails at once, as before |
| Model unknown to the catalogue | No filtering and no cap; budget is the effort's row (or the configured limit, whichever is larger), and the configured limit when no effort is set |
| Catalogue effort word outside the seven | Dropped on read, so it is never offered or budgeted |

Interview questions: [models.interview.md](../interview/models.interview.md)
