"""Queue a fact the agent inferred. Nothing is written to memory.yaml until the owner approves."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from server.agent.tools.registry import ToolContext, ToolError, tool
from server.integrations.data_repo.schemas.common import KaModel
from server.memory.pending import PendingError, queue_memory

from ..base import private_toolkit


class ProposeMemoryArgs(KaModel):
    topic: str = Field(pattern=r"^[a-z][a-z_]{1,30}$")  # e.g. career, location
    text: str = Field(min_length=1)
    type: Literal["fact", "preference", "rule"] = "fact"
    replaces: str | None = None  # id of an active memory this contradicts
    toolkit: str = Field(default="core", pattern=r"^[a-z]+$")  # which memory file


@tool(
    "propose_memory",
    "Queue a fact, preference or rule you inferred about the owner for their approval. "
    "One topic holds one entry; an existing topic is replaced. "
    "Use replaces=<memory id> when it contradicts an existing memory. Use remember instead when "
    "the owner states a fact or correction.",
    ProposeMemoryArgs,
    risk="risky",
    activity="Suggested a memory",
)
def propose_memory(args: ProposeMemoryArgs, ctx: ToolContext):
    if ctx.db is None:
        raise ToolError("conversation store not available")
    try:
        return queue_memory(
            ctx.db,
            ctx.data,
            args.text,
            args.type,
            args.replaces,
            ctx.conversation_id,
            datetime.now(),
            toolkit=args.toolkit,
            topic=args.topic,
        )
    except PendingError as e:
        raise ToolError(str(e)) from e


class ReadMemoryArgs(KaModel):
    topic: str = Field(pattern=r"^[a-z][a-z_]{1,30}$")
    toolkit: str = Field(default="core", pattern=r"^[a-z]+$")


@tool(
    "read_memory",
    "Read what is stored under one memory topic. The prompt lists the topics it leaves out "
    "('Other memory topics'); call this when a question touches one of them.",
    ReadMemoryArgs,
    risk="safe",
    activity="Read a memory",
)
def read_memory(args: ReadMemoryArgs, ctx: ToolContext):
    mem = ctx.data.memory if args.toolkit == "core" else ctx.data.toolkit_memory.get(args.toolkit)
    if mem is None:
        raise ToolError(f"no memory file for {args.toolkit}")
    by_topic = mem.active_by_topic()
    if args.toolkit != "core" and private_toolkit(args.toolkit):
        ctx.mark_private()  # same as load_toolkit: its memory, topic names included, is finance data
    entry = by_topic.get(args.topic)
    if entry is None:
        return {"topic": args.topic, "found": False, "topics": sorted(by_topic)}
    return {"topic": args.topic, "id": entry.id, "text": entry.text}
