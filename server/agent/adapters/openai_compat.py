"""One class for OpenAI, OpenRouter and Ollama: all speak the OpenAI chat API; base_url and a few fields differ."""

import os
import time
from collections.abc import Callable, Mapping
from decimal import Decimal
from urllib.parse import urlsplit

import openai

from server.config import REASONING_EFFORT, ModelConfig

from .base import AdapterError, Reply, ToolCall, Usage

OPENROUTER_URL = "https://openrouter.ai/api/v1"
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
NO_CREDITS = {"insufficient_quota", "credit_balance_exhausted"}
RETRYABLE = (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError)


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
        self.effort_refused = False  # set once OpenAI refuses reasoning_effort for this model
        self.client = client or openai.OpenAI(
            base_url=base_url, api_key=api_key, timeout=60, max_retries=0, http_client=http
        )

    def complete(self, messages: list[dict], tools: list[dict]) -> Reply:
        if self.cache:
            messages = [_cached(m) if m.get("role") == "system" else m for m in messages]
        kwargs = {
            "model": self.model, "messages": messages, self.limit_key: self.max_output_tokens,
        }  # fmt: skip
        if tools:
            kwargs["tools"] = tools
        extra: dict = {}
        provider: dict = {}
        if self.zdr:
            provider |= {"zdr": True, "data_collection": "deny"}
        if self.only:
            provider["only"] = self.only
        if self.fallbacks:
            extra["models"] = [self.model, *self.fallbacks]  # OpenRouter tries them in order
            if not self.only:
                provider["allow_fallbacks"] = True
        if provider:
            extra["provider"] = provider
        if self.reasoning:
            effort = REASONING_EFFORT.get(self.reasoning, self.reasoning)
            if self.provider == "openai":
                # OpenAI reads a top-level field; its newer models refuse tools with reasoning on
                kwargs["reasoning_effort"] = effort
            else:
                extra["reasoning"] = {"effort": effort}
        if extra:
            kwargs["extra_body"] = extra
        if self.effort_refused:
            kwargs.pop("reasoning_effort", None)
        for attempt in range(self.max_tries):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                break
            except openai.OpenAIError as e:
                if (
                    getattr(e, "code", None) in NO_CREDITS
                    or getattr(e, "type", None) == "insufficient_quota"
                ):
                    raise AdapterError("provider reports no credits remaining") from None
                param = getattr(e, "param", None)
                if param == "reasoning_effort" and "reasoning_effort" in kwargs:
                    # a model without reasoning, or one that refuses "none": call it without the
                    # field, here and from now on
                    kwargs.pop("reasoning_effort")
                    self.effort_refused = True
                    try:
                        resp = self.client.chat.completions.create(**kwargs)
                        break
                    except openai.OpenAIError as again:
                        e, param = again, getattr(again, "param", None)
                if not _retryable(e):
                    # type name and field name only: provider messages can echo headers or keys
                    field = f" (field {param})" if _field_name(param) else ""
                    raise AdapterError(f"model call failed: {type(e).__name__}{field}") from None
                if attempt == self.max_tries - 1:
                    raise AdapterError("model unavailable after retries") from None
                self.sleep(0.5 * 2**attempt)
        if not getattr(resp, "choices", None):
            raise AdapterError("model returned no choices")
        choice = resp.choices[0]
        msg = choice.message
        if getattr(choice, "finish_reason", None) == "length":
            # cut off at max_output_tokens: half a JSON draft or answer is worse than an error
            raise AdapterError("the model's reply was cut off at the output limit")
        calls = [
            ToolCall(c.id, c.function.name, c.function.arguments) for c in (msg.tool_calls or [])
        ]
        usage = _usage(resp.usage)
        return Reply(text=msg.content, tool_calls=calls, usage=usage)


def _field_name(param) -> bool:
    """A request field name like reasoning_effort or messages[2].content, never free text."""
    return isinstance(param, str) and 0 < len(param) <= 64 and all(
        c.isalnum() or c in "_.[]" for c in param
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
    cost = getattr(u, "cost", None)  # OpenRouter adds it; other providers leave it out
    return Usage(
        u.prompt_tokens, u.completion_tokens, int(cached),
        Decimal(str(cost)) if cost is not None else None,
    )  # fmt: skip


def build_adapter(
    cfg: ModelConfig, env: Mapping[str, str] = os.environ, max_tries: int = 3
) -> OpenAICompatAdapter:
    if cfg.provider == "openai":
        key = env.get("OPENAI_API_KEY")
        if not key:
            raise AdapterError("OPENAI_API_KEY not set")
        return OpenAICompatAdapter(
            cfg.model, cfg.base_url, key, max_tries=max_tries, reasoning=cfg.reasoning,
            max_output_tokens=cfg.max_output_tokens,
        )  # fmt: skip
    if cfg.provider == "openrouter":
        key = env.get("OPENROUTER_API_KEY")
        if not key:
            raise AdapterError("OPENROUTER_API_KEY not set")
        return OpenAICompatAdapter(
            cfg.model, cfg.base_url or OPENROUTER_URL, key, zdr=cfg.zdr, only=cfg.only,
            fallbacks=cfg.fallbacks, cache=cfg.cache, reasoning=cfg.reasoning, max_tries=max_tries,
            max_output_tokens=cfg.max_output_tokens, provider="openrouter",
        )  # fmt: skip
    url = cfg.base_url or "http://localhost:11434/v1"
    remote = urlsplit(url).hostname not in LOOPBACK
    return OpenAICompatAdapter(
        cfg.model, url, "ollama", max_tries=max_tries, trust_env=remote,
        max_output_tokens=cfg.max_output_tokens, provider="ollama",
    )  # fmt: skip
