"""remember: save a stated fact into a memory file at once."""

from typing import Literal

from pydantic import Field

from server.agent.tools.registry import ToolContext, ToolError, tool
from server.integrations.data_repo.loader import load_data
from server.integrations.data_repo.schemas.common import KaModel
from server.integrations.data_repo.writer import (
    ChangeError,
    Patch,
    apply_change,
    plan_change,
    plan_memory_replace,
)
from server.memory.topics import CORE_TOPICS


class RememberArgs(KaModel):
    topic: str = Field(pattern=r"^[a-z][a-z_]{1,30}$")  # e.g. career, location, celpip
    text: str = Field(min_length=1)
    replaces: str | None = None  # id of the active entry on this topic
    type: Literal["fact", "preference", "rule"] = "fact"
    toolkit: str = Field(default="core", pattern=r"^[a-z]+$")  # which memory file


@tool(
    "remember",
    "Save a fact, preference or correction the owner states, at once, under one topic. "
    "The text is the whole topic rewritten; pass replaces=<id> when the topic already exists. "
    "Reuse the topic of the memory that already covers this (shown as [topic, type]); make a new "
    "topic only when none does. Not for changing job, education or profile records.",
    RememberArgs,
    risk="risky",
    activity="Saved a memory",
    memory=True,
)
def remember(args: RememberArgs, ctx: ToolContext):
    root = ctx.config.data_repo
    today = ctx.today().isoformat()
    data = load_data(root)
    mem = data.memory if args.toolkit == "core" else data.toolkit_memory.get(args.toolkit)
    if mem is None:
        raise ToolError(f"no memory file for {args.toolkit}")
    current = mem.active_by_topic().get(args.topic)
    if current is not None and args.replaces != current.id:
        raise ToolError(
            f"topic {args.topic!r} already has {current.id}: {current.text!r}. "
            f"Call remember again with replaces={current.id} and the whole topic rewritten."
        )
    # "career_level" next to "career" leaves the old, now wrong, entry in every prompt
    stem = args.topic.split("_")[0]
    held = mem.active_by_topic().get(stem) if current is None and stem in CORE_TOPICS else None
    if held is not None and held.topic != args.topic:
        raise ToolError(
            f"{args.topic!r} belongs to the topic {stem!r}, which has {held.id}: {held.text!r}. "
            f"Call remember with topic={stem!r}, replaces={held.id} and the whole topic rewritten."
        )
    if current is None and args.replaces is not None:
        old = next((e for e in mem.active() if e.id == args.replaces), None)
        if old is None or old.topic is not None:  # an entry with no topic yet may be adopted
            raise ToolError(f"{args.replaces} is not the active entry on topic {args.topic!r}")
        current = old
    fields = {
        "type": args.type,
        "topic": args.topic,
        "text": args.text,
        "created": today,
        "updated": today,
        "status": "active",
    }
    try:
        if current is None:
            add = Patch(target="memory", op="add", scope=args.toolkit, fields=fields)
            plan = plan_change(root, add)
        else:
            plan = plan_memory_replace(root, args.toolkit, fields, current.id, today)
        commit = apply_change(root, plan)
    except ChangeError as e:
        raise ToolError(str(e)) from e
    return {"id": plan.key, "commit": commit}
