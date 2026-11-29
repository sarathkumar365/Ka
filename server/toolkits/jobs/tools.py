"""Jobs toolkit: current postings from the web. The query holds only the role and place asked for."""

from pydantic import Field

from server.agent.tools.registry import ToolContext, tool
from server.integrations.data_repo.schemas.common import KaModel
from server.web.guard import refuse_personal
from server.web.providers import MAX_RESULTS, web_search


class FindPostingsArgs(KaModel):
    role: str = Field(min_length=2, max_length=100)
    location: str | None = Field(default=None, max_length=100)


@tool(
    "jobs_find_postings",
    "Search the web for current job postings for a role, optionally in a place. Returns up to 5 "
    "results with title, link and date. Pass only the role and place; never the owner's details.",
    FindPostingsArgs,
    risk="safe",
    toolkit="jobs",
    untrusted=True,
    flag="web_search",
    activity="Searched job postings",
)
def find_postings(args: FindPostingsArgs, ctx: ToolContext):
    query = f"{args.role} jobs" + (f" in {args.location}" if args.location else "")
    refuse_personal(query, ctx)
    return {"results": web_search(query, MAX_RESULTS)}
