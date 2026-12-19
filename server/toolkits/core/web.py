"""Core web tools: search returns a few short highlights with links; fetch_page reads one page."""

import json

from pydantic import Field, field_validator

from server.agent.context import conversation_read_untrusted, known_urls, norm_url
from server.agent.core import PendingWrite
from server.agent.tools.registry import ToolContext, to_json, tool
from server.integrations.data_repo.schemas.common import KaModel
from server.web.guard import refuse_personal
from server.web.providers import MAX_RESULTS, fetch_page, web_search


class WebSearchArgs(KaModel):
    query: str = Field(min_length=2, max_length=300)
    limit: int = Field(default=MAX_RESULTS, ge=1)

    @field_validator("limit")
    @classmethod
    def _cap(cls, v: int) -> int:
        return min(v, MAX_RESULTS)  # a model asking for 10 gets 5, not an error and a retry


class FetchPageArgs(KaModel):
    url: str = Field(min_length=8, max_length=2000)


def _summariser(ctx: ToolContext):
    """Extraction model for long pages, or plain cutting when none can be built."""
    from server.agent.core import AdapterError
    from server.agent.routing import adapter_for
    from server.config import ConfigError

    try:
        adapter = adapter_for(ctx.config, "page_summary")
    except (AdapterError, ConfigError):
        return None

    if ctx.wrap_adapter is not None:
        adapter = ctx.wrap_adapter(adapter)

    def summarise(text: str) -> str:
        msg = "Summarise this web page in at most 300 words. Keep facts, numbers and dates.\n\n"
        return adapter.complete([{"role": "user", "content": msg + text}], []).text or ""

    return summarise


@tool(
    "web_search",
    "Search the web. Returns up to 5 short highlights, each with title, link and date. Use for "
    "recent or fast-changing facts; never for the owner's own data. Read a full page with "
    "fetch_page.",
    WebSearchArgs,
    risk="safe",
    untrusted=True,
    flag="web_search",
    activity="Searched the web",
)
def search(args: WebSearchArgs, ctx: ToolContext):
    refuse_personal(args.query, ctx)
    return {"results": web_search(args.query, args.limit)}


@tool(
    "fetch_page",
    "Read one public web page as text (menus and footers removed; long pages are shortened).",
    FetchPageArgs,
    risk="safe",
    untrusted=True,
    flag="web_search",
    activity="Read a web page",
)
def page(args: FetchPageArgs, ctx: ToolContext):
    refuse_personal(args.url, ctx)  # a URL can carry data out as easily as a query
    # After outside text, a link the person never saw could be text telling Ka to send data out
    # in a query string. Links from the person or from search results open; anything else asks.
    history = ctx.db.messages(ctx.conversation_id) if ctx.db and ctx.conversation_id else []
    if conversation_read_untrusted(history) and norm_url(args.url) not in known_urls(history):
        return PendingWrite(
            summary=f"Open {args.url}?",
            diff=args.url,
            apply=lambda: json.dumps(to_json(fetch_page(args.url, summarise=_summariser(ctx)))),
            outbound=True,
        )
    return fetch_page(args.url, summarise=_summariser(ctx))
