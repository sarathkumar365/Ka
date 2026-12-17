"""Shared guard for every tool that sends a query or URL to an outside search company."""

import re
from typing import TYPE_CHECKING

from server.agent.tools.registry import ToolError

if TYPE_CHECKING:
    from server.agent.tools.registry import ToolContext


def _personal_terms(ctx: "ToolContext") -> list[str]:
    accounts = ctx.data.accounts.accounts
    return [t.lower() for a in accounts for t in (a.label, a.bank) if t and len(t) >= 3]


def refuse_personal(query: str, ctx: "ToolContext") -> None:
    """In a finance chat, or one with an attached file, nothing personal may leave in a query: it
    goes to an outside company, and a planted line in a file could ask for it."""
    if (
        ctx.db is None
        or ctx.conversation_id is None
        or not ctx.db.hides_content(ctx.conversation_id)
    ):
        return
    low = query.lower()
    if re.search(r"\d{4,}", query) or any(t in low for t in _personal_terms(ctx)):
        raise ToolError("query looks personal; rephrase it without amounts or account names")
