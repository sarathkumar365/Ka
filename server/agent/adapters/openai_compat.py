"""One class for OpenAI, OpenRouter and Ollama: all speak the OpenAI chat API; base_url and a few fields differ."""

import logging
import os
import time
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import openai

from server.agent.core import AdapterError, Reply, ToolCall, Usage
from server.config import ModelConfig
from server.integrations.openrouter_catalog import Capabilities

log = logging.getLogger(__name__)
_WARNED: set[str] = set()  # answering names already warned about: every call would repeat it

OPENROUTER_URL = "https://openrouter.ai/api/v1"
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
NO_CREDITS = {"insufficient_quota", "credit_balance_exhausted"}
RETRYABLE = (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError)


# Output tokens per effort, thinking included; a model's own limit caps it.
BUDGET = {
    "none": 8000, "minimal": 8000, "low": 8000, "medium": 16000, "high": 40000,
    "xhigh": 64000, "max": 64000,
}  # fmt: skip


def output_budget(effort: str | None, caps: Capabilities | None, configured: int) -> int:
    """Output limit for one call. No effort sent means the model's own default effort applies;
    nothing known about the effort means the configured limit. A configured limit above the
    table wins. A model's own limit caps either."""
    row = effort or (caps.default_effort if caps else None)
    wanted = max(BUDGET[row], configured) if row else configured
    limit = caps.max_completion_tokens if caps else None
    return min(wanted, limit) if limit else wanted


def _takes_effort(effort: str, caps: Capabilities) -> bool:
    """A model that lists no efforts has no control to refuse; "none" also needs can_turn_off."""
    if not caps.efforts:
        return True
    return effort in caps.efforts and (effort != "none" or caps.can_turn_off)


def usable_fallbacks(
    fallbacks: list[str],
    effort: str | None,
    has_images: bool,
    capabilities: Callable[[str], Capabilities | None],
) -> list[str]:
    """Fallbacks that can serve this call: one that would refuse the effort or the images is left
    out, because OpenRouter sends a refused request on to the next model anyway. Unknown models
    stay: nothing says they cannot."""
    usable = []
    for fid in fallbacks:
        caps = capabilities(fid)
        if caps and effort and not _takes_effort(effort, caps):
            continue
        if caps and has_images and not caps.vision:
            continue
        usable.append(fid)
    return usable


def _has_images(messages: list[dict]) -> bool:
    return any(
        isinstance(p, dict) and p.get("type") == "image_url"
        for m in messages
        if isinstance(m.get("content"), list)
        for p in m["content"]
    )


def _retryable(e: Exception) -> bool:
    if isinstance(e, RETRYABLE):
        return True
    return isinstance(e, openai.APIStatusError) and e.status_code >= 500


class OpenAICompatAdapter:
    def __init__(
        self,
        model: str,
        base_url: str | None,
        api_key: str | None,
        client=None,
        sleep: Callable[[float], None] = time.sleep,
        max_tries: int = 3,
        zdr: bool = False,
        only: list[str] | None = None,
        fallbacks: list[str] | None = None,
        cache: bool = False,
        reasoning: str | None = None,
        trust_env: bool = True,
        max_output_tokens: int = 8000,
        provider: str = "openai",
        capabilities: Callable[[str], Capabilities | None] = lambda _id: None,
    ) -> None:
        self.model, self.sleep, self.max_tries, self.zdr = model, sleep, max_tries, zdr
        self.only = only or []
        self.fallbacks, self.cache, self.reasoning = fallbacks or [], cache, reasoning
        # trust_env off: a proxy variable must not carry a call to this machine somewhere else
        http = None if trust_env else openai.DefaultHttpxClient(trust_env=False)
        # OpenAI's reasoning models refuse max_tokens; OpenRouter and Ollama read max_tokens.
        self.limit_key = "max_completion_tokens" if provider == "openai" else "max_tokens"
        self.max_output_tokens = max_output_tokens
        self.provider = provider
        self.capabilities = capabilities
        self.effort_refused = False  # set once OpenAI refuses reasoning_effort for this model
        self.client = client or openai.OpenAI(
            base_url=base_url, api_key=api_key, timeout=60, max_retries=0, http_client=http
        )

    def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: str | None = None,
        on_text: Callable[[str], None] | None = None,
    ) -> Reply:
        """With `on_text`, the reply streams: each piece of answer text goes to it as it arrives,
        and the whole Reply is still returned. Retries only happen before the first piece."""
        if self.cache:
            messages = [_cached(m) if m.get("role") == "system" else m for m in messages]
        caps = self.capabilities(self.model)
        # "none" goes only to a model that can turn thinking off; otherwise it thinks as it defaults
        effort = self.reasoning
        if effort == "none" and caps and not caps.can_turn_off and self.provider == "openrouter":
            effort = None
        kwargs = {
            "model": self.model, "messages": messages,
            self.limit_key: output_budget(effort, caps, self.max_output_tokens),
        }  # fmt: skip
        if tools:
            kwargs["tools"] = tools
            if tool_choice:  # "none": the history keeps its tool blocks, the model may not call
                kwargs["tool_choice"] = tool_choice
        extra: dict = {}
        provider: dict = {}
        if self.zdr:
            provider |= {"zdr": True, "data_collection": "deny"}
        if self.only:
            provider["only"] = self.only
        fallbacks = usable_fallbacks(
            self.fallbacks, effort, _has_images(messages), self.capabilities
        )
        if fallbacks:
            extra["models"] = [self.model, *fallbacks]  # OpenRouter tries them in order
            if not self.only:
                provider["allow_fallbacks"] = True
        if provider:
            extra["provider"] = provider
        if effort:
            if self.provider == "openai":
                # OpenAI reads a top-level field; its newer models refuse tools with reasoning on
                kwargs["reasoning_effort"] = effort
            else:
                extra["reasoning"] = {"effort": effort}
        if extra:
            kwargs["extra_body"] = extra
        if self.effort_refused:
            kwargs.pop("reasoning_effort", None)
        sent = False  # text went to on_text: from now on a failure may not retry or restart
        if on_text is not None:
            kwargs["stream"] = True
            kwargs["stream_options"] = {"include_usage": True}  # OpenAI and Ollama need asking

            def emit(piece: str) -> None:
                nonlocal sent
                sent = True
                on_text(piece)

        def call():
            resp = self.client.chat.completions.create(**kwargs)
            return resp if on_text is None else _read_stream(resp, emit)

        stripped = False  # thinking blocks removed once, if the provider refuses them
        for attempt in range(self.max_tries):
            try:
                resp = call()
                break
            except openai.OpenAIError as e:
                if sent:  # a restart would show the text twice
                    raise AdapterError(f"model stream failed: {type(e).__name__}") from None
                if (
                    getattr(e, "code", None) in NO_CREDITS
                    or getattr(e, "type", None) == "insufficient_quota"
                ):
                    raise AdapterError(
                        "provider reports no credits remaining",
                        user="The model provider has no credits left.",
                    ) from None
                param = getattr(e, "param", None)
                if param == "reasoning_effort" and "reasoning_effort" in kwargs:
                    # a model without reasoning, or one that refuses "none": call it without the
                    # field, here and from now on
                    kwargs.pop("reasoning_effort")
                    self.effort_refused = True
                    try:
                        resp = call()
                        break
                    except openai.OpenAIError as again:
                        if sent:
                            raise AdapterError(
                                f"model stream failed: {type(again).__name__}"
                            ) from None
                        e, param = again, getattr(again, "param", None)
                if (
                    isinstance(e, openai.BadRequestError)
                    and not stripped
                    and any("reasoning_details" in m for m in kwargs["messages"])
                ):
                    # earlier thinking from another model can be refused: answer without it
                    stripped = True
                    kwargs["messages"] = [
                        {k: v for k, v in m.items() if k != "reasoning_details"}
                        for m in kwargs["messages"]
                    ]
                    try:
                        resp = call()
                        break
                    except openai.OpenAIError as again:
                        if sent:
                            raise AdapterError(
                                f"model stream failed: {type(again).__name__}"
                            ) from None
                        e, param = again, getattr(again, "param", None)
                if not _retryable(e):
                    # type name and field name only: provider messages can echo headers or keys
                    field = f" (field {param})" if _field_name(param) else ""
                    raise AdapterError(f"model call failed: {type(e).__name__}{field}") from None
                if attempt == self.max_tries - 1:
                    raise AdapterError(
                        "model unavailable after retries",
                        user="The model is not answering right now. Try again later.",
                    ) from None
                self.sleep(0.5 * 2**attempt)
        if not getattr(resp, "choices", None):
            raise AdapterError("model returned no choices")
        choice = resp.choices[0]
        msg = choice.message
        if getattr(choice, "finish_reason", None) == "length":
            # cut off at max_output_tokens: half a JSON draft or answer is worse than an error
            raise AdapterError(
                "the model's reply was cut off at the output limit",
                user="The reply was cut off at the output limit.",
            )
        calls = [
            ToolCall(c.id, c.function.name, c.function.arguments) for c in (msg.tool_calls or [])
        ]
        usage = _usage(resp.usage)
        details = getattr(msg, "reasoning_details", None)
        if details is None:
            details = (getattr(msg, "model_extra", None) or {}).get("reasoning_details")
        asked = [self.model, *fallbacks]
        return Reply(
            text=msg.content, tool_calls=calls, usage=usage,
            model=self._requested_id(getattr(resp, "model", "") or "", asked),
            reasoning_details=details or None,
        )  # fmt: skip

    def _requested_id(self, answered: str, asked: list[str]) -> str:
        """The id from this request that `answered` names. Providers may answer under the dated
        `canonical_slug`; stored thinking is matched by the id Ka asked for."""
        if not answered or answered in asked:
            return answered
        for model_id in asked:
            caps = self.capabilities(model_id)
            if caps and caps.canonical_slug == answered:
                return model_id
        if answered not in _WARNED:
            _WARNED.add(answered)
            log.warning("model answered under a name not in the request: %s", answered)
        return answered


def _read_stream(stream: Iterable, emit: Callable[[str], None]):
    """Join a streamed reply into the shape of a whole one, so the code after the call reads both
    the same way. Text pieces go to `emit` as they arrive. Tool calls arrive in pieces keyed by
    `index`: id and name once, arguments in parts."""
    try:
        return _join_stream(stream, emit)
    finally:  # a stream left open holds its connection until garbage collection
        close = getattr(stream, "close", None)
        if close:
            close()


def _join_stream(stream: Iterable, emit: Callable[[str], None]):
    text: list[str] = []
    calls: dict[int, dict] = {}
    details: list[dict] = []
    usage = finish = None
    model = ""
    for chunk in stream:
        model = model or (getattr(chunk, "model", "") or "")
        if getattr(chunk, "usage", None) is not None:
            usage = chunk.usage  # OpenRouter sends it on its own chunk at the end
        for choice in getattr(chunk, "choices", None) or []:
            finish = getattr(choice, "finish_reason", None) or finish
            delta = getattr(choice, "delta", None)
            if delta is None:
                continue
            piece = getattr(delta, "content", None)
            if piece:
                text.append(piece)
                emit(piece)
            for c in getattr(delta, "tool_calls", None) or []:
                slot = calls.setdefault(c.index, {"id": None, "name": None, "arguments": ""})
                fn = getattr(c, "function", None)
                slot["id"] = slot["id"] or getattr(c, "id", None)
                slot["name"] = slot["name"] or getattr(fn, "name", None)
                slot["arguments"] += getattr(fn, "arguments", None) or ""
            got = getattr(delta, "reasoning_details", None)
            if got is None:
                got = (getattr(delta, "model_extra", None) or {}).get("reasoning_details")
            details.extend(got or [])
    if finish == "error":  # OpenRouter's mid-stream error, if the SDK did not raise on it
        raise AdapterError("model stream reported an error")
    # some servers stream tool calls without an id; the result message needs one to point at
    tool_calls = [
        SimpleNamespace(
            id=c["id"] or f"call_{i}_{uuid4().hex[:8]}",
            function=SimpleNamespace(name=c["name"], arguments=c["arguments"]),
        )
        for i, c in sorted(calls.items())
    ]
    message = SimpleNamespace(
        content="".join(text) if text else None, tool_calls=tool_calls or None,
        reasoning_details=_join_details(details),
    )  # fmt: skip
    choice = SimpleNamespace(message=message, finish_reason=finish)
    return SimpleNamespace(choices=[choice], usage=usage, model=model)


def _join_details(pieces: list[dict]) -> list[dict] | None:
    """Thinking blocks stream in pieces. Pieces with the same index and type are one block:
    its text, summary and data are joined in order, and any other field takes the last value
    that is not null. The result has the shape a whole reply returns, in first-seen order."""
    blocks: dict[tuple, dict] = {}
    for p in pieces:
        if not isinstance(p, dict):
            p = p.model_dump() if hasattr(p, "model_dump") else dict(vars(p))
        key = (p.get("index"), p.get("type"))
        block = blocks.setdefault(key, {})
        for k, v in p.items():
            if k in ("text", "summary", "data") and isinstance(v, str):
                block[k] = (block.get(k) or "") + v
            elif v is not None or k not in block:
                block[k] = v
    return list(blocks.values()) or None


def _field_name(param) -> bool:
    """A request field name like reasoning_effort or messages[2].content, never free text."""
    return (
        isinstance(param, str)
        and 0 < len(param) <= 64
        and all(c.isalnum() or c in "_.[]" for c in param)
    )


def _cached(message: dict) -> dict:
    """System prompt as a text part with a cache breakpoint: it repeats on every step."""
    content = message.get("content")
    if not isinstance(content, str):
        return message
    part = {"type": "text", "text": content, "cache_control": {"type": "ephemeral"}}
    return {**message, "content": [part]}


def _usage(u) -> Usage:
    if not u:
        return Usage()
    details = getattr(u, "prompt_tokens_details", None)
    cached = getattr(details, "cached_tokens", 0) or 0
    thought = getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0) or 0
    cost = getattr(u, "cost", None)  # OpenRouter adds it; other providers leave it out
    return Usage(
        u.prompt_tokens, u.completion_tokens, int(cached),
        Decimal(str(cost)) if cost is not None else None, int(thought),
    )  # fmt: skip


def build_adapter(
    cfg: ModelConfig,
    env: Mapping[str, str] = os.environ,
    max_tries: int = 3,
    capabilities: Callable[[str], Capabilities | None] = lambda _id: None,
) -> OpenAICompatAdapter:
    if cfg.provider == "openai":
        key = env.get("OPENAI_API_KEY")
        if not key:
            raise AdapterError(
                "OPENAI_API_KEY not set",
                user="The chat model is not set up. Check the server settings.",
            )
        return OpenAICompatAdapter(
            cfg.model, cfg.base_url, key, max_tries=max_tries, reasoning=cfg.reasoning,
            max_output_tokens=cfg.max_output_tokens,
        )  # fmt: skip
    if cfg.provider == "openrouter":
        key = env.get("OPENROUTER_API_KEY")
        if not key:
            raise AdapterError(
                "OPENROUTER_API_KEY not set",
                user="The chat model is not set up. Check the server settings.",
            )
        return OpenAICompatAdapter(
            cfg.model, cfg.base_url or OPENROUTER_URL, key, zdr=cfg.zdr, only=cfg.only,
            fallbacks=cfg.fallbacks, cache=cfg.cache, reasoning=cfg.reasoning, max_tries=max_tries,
            max_output_tokens=cfg.max_output_tokens, provider="openrouter",
            capabilities=capabilities,
        )  # fmt: skip
    url = cfg.base_url or "http://localhost:11434/v1"
    remote = urlsplit(url).hostname not in LOOPBACK
    return OpenAICompatAdapter(
        cfg.model, url, "ollama", max_tries=max_tries, trust_env=remote,
        max_output_tokens=cfg.max_output_tokens, provider="ollama",
    )  # fmt: skip
