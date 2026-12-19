"""Agent tasks: a saved brief run through the normal agent loop, headless and inside limits."""

import json
from datetime import datetime

from server.agent.core import BLOCKED, Event, PendingWrite
from server.agent.tools import ToolContext, ToolError, run_tool
from server.agent.turn import run_turn
from server.memory.pending import queue_tool_write

from .runner import BudgetAdapter, RunContext
from .tasks import ScheduledTask

# A loop must not make more loops, or write into every future prompt, with no one watching.
HEADLESS_HIDDEN = frozenset({"loops_schedule_task", "remember"})


def agent_task_body(
    task: ScheduledTask, rc: RunContext, ctx: ToolContext, adapter, now: datetime
) -> dict:
    db = ctx.db
    conv = db.new_conversation(now)
    for name in task.toolkits:
        db.add_toolkit(conv, name, now)
    queued: list[int] = []
    direct = task.mode == "direct"

    def queue(tool: str, args: dict, proposal: PendingWrite | None, after_untrusted: bool) -> str:
        if tool == "propose_memory":  # it queues its own memory card; a second card would repeat it
            if after_untrusted:
                return BLOCKED
            try:
                return json.dumps(run_tool(tool, args, ctx), default=str)
            except ToolError as e:
                return f"error: {e}"
        summary = proposal.summary if proposal else f"{tool}: {args.get('text') or args}"
        diff = proposal.diff if proposal else ""
        queued.append(
            queue_tool_write(
                db, tool, args, summary, diff, rc.run_id, now, after_untrusted, task_id=task.id
            )
        )
        return "queued for the owner's approval; nothing was changed yet"

    def on_event(e: Event) -> None:
        if e.kind == "tool_call":
            rc.budget.charge_tool()

    outer = ctx.wrap_adapter  # the account's daily cap, when the caller set one
    ctx.wrap_adapter = lambda a: BudgetAdapter(outer(a) if outer else a, rc.budget)
    answer = run_turn(
        task.brief, conv_id=conv, db=db, adapter=BudgetAdapter(adapter, rc.budget), ctx=ctx,
        hidden=HEADLESS_HIDDEN,
        # shadow: every risky call becomes a card; direct: writes apply (still blocked after
        # untrusted content, like a chat); a link to open after outside text is never approved
        approve=lambda p: direct and not p.outbound, on_event=on_event, now=lambda: now,
        queue_risky=None if direct else queue,
    )  # fmt: skip
    if queued:
        db.add_activity(
            "loop", f"{task.name} queued {len(queued)} change(s) for approval", now, conv
        )
    return {"answer": answer, "conversation_id": conv, "queued": len(queued)}
