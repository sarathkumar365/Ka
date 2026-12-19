"""Profile toolkit: the owner's profile, work history, keyword search, edits and past chats."""

from dataclasses import asdict
from typing import Any

from pydantic import Field

from server.agent.core import PendingWrite
from server.agent.tools.registry import ToolContext, ToolError, tool
from server.integrations.data_repo.loader import KaData
from server.integrations.data_repo.schemas.common import KaModel
from server.integrations.data_repo.writer import ChangeError, Patch, apply_change, plan_change

SNIPPET_CHARS = 160


class NoArgs(KaModel):
    pass


class JobsArgs(KaModel):
    include_retired: bool = False


class SearchArgs(KaModel):
    query: str = Field(min_length=1)
    limit: int = Field(default=20, ge=1, le=100)


@tool(
    "profile_get",
    "Return the owner's profile.",
    NoArgs,
    risk="safe",
    toolkit="profile",
    activity="Read your profile",
)
def get(args: NoArgs, ctx: ToolContext):
    return ctx.data.profile


@tool(
    "profile_work_history",
    "Return the owner's own work history: domains, jobs and their highlights (retired ones only "
    "on request). Each job has a `key` to use with profile_propose_change.",
    JobsArgs,
    risk="safe",
    toolkit="profile",
    activity="Read your jobs",
)
def work_history(args: JobsArgs, ctx: ToolContext):
    out = ctx.data.jobs.model_dump(mode="json")
    if not args.include_retired:
        for job in out["jobs"]:
            job["highlights"] = [h for h in job["highlights"] if not h["retired"]]
    for job in out["jobs"]:
        job["key"] = (
            f"{job['company']}|{job['start']}"  # what profile_propose_change needs to address a job
        )
    return out


def _text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_text(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(_text(v) for v in value)
    return "" if value is None else str(value)


FINANCE_FILES = {"accounts.yaml", "rules/merchants.yaml"}


def _records(data: KaData) -> list[tuple[str, str, str, str | None]]:
    """(file, id, searchable text, job key for a highlight so the answer can name the employer)."""

    def dump(m):
        return m.model_dump(mode="json")

    out: list[tuple[str, str, str, str | None]] = [
        ("profile.yaml", "profile", _text(dump(data.profile)), None)
    ]
    out += [("education.yaml", e.id, _text(dump(e)), None) for e in data.education.entries]
    out += [("jobs.yaml", d.id, _text(dump(d)), None) for d in data.jobs.domains]
    for job in data.jobs.jobs:
        out.append(
            (
                "jobs.yaml",
                f"{job.company}|{job.start}",
                _text(dump(job.model_copy(update={"highlights": []}))),
                None,
            )
        )
        key = f"{job.company}|{job.start}"
        out += [("jobs.yaml", h.id, _text(dump(h)), key) for h in job.highlights]
    out += [("guardrails.yaml", g.id, _text(dump(g)), None) for g in data.guardrails.rules]
    out += [("memory/core.yaml", m.id, _text(dump(m)), None) for m in data.memory.entries]
    out += [("accounts.yaml", a.id, _text(dump(a)), None) for a in data.accounts.accounts]
    out += [("rules/merchants.yaml", r.id, _text(dump(r)), None) for r in data.merchant_rules.rules]
    out += [("other.yaml", r.id, _text(dump(r)), None) for r in data.other.records]
    return out


@tool(
    "profile_search",
    "Keyword search across all personal data files.",
    SearchArgs,
    risk="safe",
    toolkit="profile",
    activity="Searched your data",
)
def search(args: SearchArgs, ctx: ToolContext):
    needle = args.query.casefold().strip()
    if not needle:
        raise ToolError("query must not be blank")
    hits = [
        {"file": f, "id": i, "snippet": t[:SNIPPET_CHARS], **({"job": j} if j else {})}
        for f, i, t, j in _records(ctx.data)
        if needle in t.casefold()
    ]
    if any(h["file"] in FINANCE_FILES for h in hits[: args.limit]):
        ctx.mark_private()  # account numbers and merchant rules are finance data
    return {"hits": hits[: args.limit], "truncated": len(hits) > args.limit}


FINANCE_TARGETS = {"account", "merchant_rule", "transaction_type"}


@tool(
    "profile_propose_change",
    "Propose an edit to personal data (profile, jobs, highlights, guardrails, accounts, ...). "
    "Shows a diff; nothing is saved until the owner approves. "
    "A job is addressed by the `key` profile_work_history returns.",
    Patch,
    approval=True,
    risk="risky",
    toolkit="profile",
    activity="Proposed a change to your data",
)
def propose_change(args: Patch, ctx: ToolContext):
    root = ctx.config.data_repo
    if args.target in FINANCE_TARGETS:
        ctx.mark_private()  # the diff shows account or merchant data
    try:
        plan = plan_change(root, args)
    except ChangeError as e:
        raise ToolError(str(e)) from e

    def apply() -> str:
        try:
            return f"committed {apply_change(root, plan)}"
        except ChangeError as e:
            raise ToolError(str(e)) from e

    return PendingWrite(summary=plan.message, diff=plan.diff, apply=apply)


class ConversationSearchArgs(KaModel):
    query: str = Field(min_length=1)
    limit: int = Field(default=10, ge=1, le=50)


@tool(
    "profile_search_conversations",
    "Keyword search across past chats with the owner. Returns snippets with conversation ids.",
    ConversationSearchArgs,
    risk="safe",
    toolkit="profile",
    activity="Searched past chats",
)
def search_conversations(args: ConversationSearchArgs, ctx: ToolContext):
    if ctx.db is None:
        raise ToolError("conversation store not available")
    hits = ctx.db.search(args.query, args.limit)
    if any(ctx.db.is_private(h.conversation_id) for h in hits):
        ctx.mark_private()  # snippets from a finance chat carry its amounts
    return {"hits": [asdict(h) for h in hits]}
