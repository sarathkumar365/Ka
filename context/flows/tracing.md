# Flow: tracing

**Summary.** With the `tracing` flag on, every chat turn becomes one trace and each model call and tool call inside it a span, with inputs, outputs, tokens, cost and time. Spans are plain OpenTelemetry, exported over OTLP/HTTP to a self-hosted Langfuse in Docker, so prompts that hold finance data stay on this machine. With the flag off, or the Langfuse keys missing, nothing is recorded and the helpers cost nothing.

```mermaid
flowchart LR
    T[run_turn] -->|turn_span| S1[turn]
    A[TracedAdapter.complete] -->|generation span| S2[model]
    X[KaSession.traced] -->|tool_span| S3[tool:name]
    S1 --> P[TracerProvider + BatchSpanProcessor]
    S2 --> P
    S3 --> P
    P -->|OTLP/HTTP, Basic auth| L[Langfuse /api/public/otel/v1/traces]
```

## Worked example

`ka serve` with `tracing: true` and `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` in `.env`. The app lifespan calls `setup_tracing` (`server/tracing.py`), which builds a private `TracerProvider` (not the global one: OpenTelemetry lets the global be set once, which tests would trip over) with an `OTLPSpanExporter` pointed at `LANGFUSE_BASE_URL` (default `http://localhost:3000`) plus `/api/public/otel/v1/traces`, a Basic header from the two keys and `x-langfuse-ingestion-version: 4` (without it Langfuse can take minutes to show new data). `create_app` wraps each category's adapter factory with `traced_factory` (task `chat`, `extraction`, `classification`, `reasoning`), so every model call anywhere — chat, extraction, suggestions, intake, loops — passes through `TracedAdapter`. A question runs `run_turn`, which opens `turn_span` and puts the user id and conversation id in a context variable; each child span copies them as `langfuse.user.id` and `langfuse.session.id`, so Langfuse can filter by either. The model span is a `generation` with `gen_ai.request.model`, `gen_ai.usage.input_tokens`/`output_tokens`, cached tokens and `gen_ai.usage.cost` when the provider reports it. `gen_ai.request.model` and `ka.requested_model` are the adapter's `model` (the one asked first: a chat's chosen model or the configured one); the model that answered, when a fallback took over, is `gen_ai.response.model` from `Reply.model`. `ka.effort` is the effort word the adapter sends (absent when none is set), and `gen_ai.usage.reasoning_tokens` the thinking tokens (already counted in the output tokens). `traced_factory` passes the chat's `choice` through to the factory it wraps. Inputs and outputs are capped at 20,000 characters. The input leaves out every `reasoning_details` (the provider's thinking blocks, sent back to the model that wrote them, [send-back](models/send-back.md)).

## Post-build setup (owner)

Full steps, with Langfuse's minimum VM (4 cores, 16 GiB, checked 27 Nov 2026) and the hand checks, are in `Docs/post-build-setup.md` step 5. In short: Docker Compose on the home server over Tailscale, keys in `.env`, flag `tracing` on (feedback is always on).

## Feedback scores

A thumbs rating on a reply is posted to Langfuse as score `user-feedback` (BOOLEAN, 1 up, 0 down) on that turn's trace, with a fixed id so a changed rating overwrites. The note is the score comment, withheld for private chats. Filtering `user-feedback = false` in Langfuse is the review list. Detail in `chat/feedback.md`.

## Why this way

- **Plain OpenTelemetry, not the Langfuse SDK.** Vendor-neutral spans; Langfuse reads `gen_ai.*` and `langfuse.*` attributes. Switching backends is an endpoint change.
- **Wrap the adapter, not each call site.** One class covers every model call, now and later.
- **No content from private chats.** A finance conversation's, or one with an attached file's (`Db.hides_content`), model, tool and turn spans export timings and token counts only, and its rating note is not sent. Since the private model route went (22 Nov), finance chats use the chat model, so the model span cannot tell by its task: `turn_span` puts the chat's private check in a context variable and `TracedAdapter` asks it on every call, so the first call after a finance tool already carries no content. Work outside a turn that reads finance data (extraction of a private chat, category suggestions) runs inside `private_content()`. Tool and turn spans decide at their end, because a chat turns private in the turn that first reads finance data.
- **Self-hosted.** LangSmith self-hosting needs an enterprise plan; Langfuse runs free in Docker.

## Failure cases

| Case | Result |
|---|---|
| Flag off or keys missing | `setup_tracing` returns False; spans are no-ops |
| Langfuse down | the batch exporter drops spans after its retries; chat is unaffected |
| Very long chat | span text capped at 20,000 characters |

Source: `server/tracing.py`, `server/agent/turn.py`, `server/api/app.py`, `server/cli.py`
