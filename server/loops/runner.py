"""One run of a scheduled task: checks the stop switches, enforces hard limits, logs the result."""

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from server.agent.core import call_inner
from server.config import Price
from server.store.db import Db

from .tasks import RunCounts, RunLimits, ScheduledTask, TaskStore

log = logging.getLogger(__name__)
PAUSED = "loops_paused"


class LimitHit(Exception):
    pass


def estimate_cost(prices: Mapping[str, Price], model: str, usage) -> Decimal | None:
    """Cost from tokens when the provider sends none. An unlisted model counts at the dearest
    listed price, so a cap can only stop too early, never too late. No prices: unknown."""
    if not prices:
        return None
    p = prices.get(model) or max(prices.values(), key=lambda x: x.input_per_m + x.output_per_m)
    million = Decimal(1_000_000)
    return (Decimal(usage.prompt_tokens) * p.input_per_m
            + Decimal(usage.completion_tokens) * p.output_per_m) / million  # fmt: skip


class Budget:
    def __init__(
        self, limits: RunLimits, clock: Callable[[], float] = time.monotonic,
        prices: Mapping[str, Price] | None = None,
    ) -> None:  # fmt: skip
        self.limits, self.clock, self.prices = limits, clock, prices or {}
        self.started = clock()
        self.counts = RunCounts()

    def check(self) -> None:
        c, lim = self.counts, self.limits
        if self.clock() - self.started > lim.seconds:
            raise LimitHit("seconds limit reached")
        if c.model_calls > lim.model_calls:
            raise LimitHit("model_calls limit reached")
        if c.tool_calls > lim.tool_calls:
            raise LimitHit("tool_calls limit reached")
        if c.cost_usd > lim.cost_usd:
            raise LimitHit("cost_usd limit reached")

    def charge_model(self, usage, model: str = "unknown") -> None:
        self.counts.model_calls += 1
        cost = getattr(usage, "cost_usd", None)
        if cost is None:
            cost = estimate_cost(self.prices, model, usage)
        if cost is not None:
            self.counts.cost_usd += Decimal(cost)
        self.check()

    def charge_tool(self) -> None:
        self.counts.tool_calls += 1
        self.check()


class BudgetAdapter:
    """Counts every model call of a run against its limits."""

    def __init__(self, inner, budget: Budget) -> None:
        self.inner, self.budget = inner, budget

    @property
    def model(self) -> str:  # the inner adapter's, read live: a fallback inside changes it
        return getattr(self.inner, "model", "unknown")

    def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: str | None = None,
        on_text: Callable[[str], None] | None = None,
    ):
        self.budget.check()
        reply = call_inner(self.inner, messages, tools, tool_choice, on_text)
        self.budget.charge_model(reply.usage, reply.model or self.model)
        return reply


@dataclass
class RunContext:
    budget: Budget
    store: TaskStore
    run_id: int
    task: ScheduledTask
    queued: list[int] = field(default_factory=list)


def paused(db: Db) -> bool:
    return db.get_state(PAUSED) == "1"


def _alert(
    db: Db, task: ScheduledTask, run_id: int, title: str, detail: str, now: datetime
) -> None:
    """One open alert per task: a task failing every run does not pile up cards."""
    if any(p.kind == "alert" and p.payload.get("task_id") == task.id for p in db.list_pending()):
        return
    payload = {"title": title, "detail": detail, "task_id": task.id, "run_id": run_id}
    db.add_pending("alert", payload, "loop", now, f"run:{run_id}")


def run_task(
    task: ScheduledTask,
    db: Db,
    body: Callable[[ScheduledTask, RunContext], dict | None],
    now: datetime,
    prices: Mapping[str, Price] | None = None,
) -> int:
    store = TaskStore(db)
    if paused(db) or task.status != "active":
        why = "stop switch on" if paused(db) else "task paused"
        run_id = store.start_run(task.id, now, status="skipped")
        store.finish_run(run_id, "skipped", why, RunCounts(), {}, now)
        return run_id
    run_id = store.start_run(task.id, now)
    budget = Budget(task.limits, prices=prices)
    rc = RunContext(budget, store, run_id, task)
    status, reason, result = "ok", "", {}
    try:
        result = body(task, rc) or {}
        budget.check()
    except LimitHit as e:
        status, reason = "stopped", str(e)
        _alert(db, task, run_id, f"{task.name} stopped", f"{e}; nothing more was done", now)
    except Exception as e:
        log.exception("task %s failed", task.id)
        status, reason = "failed", type(e).__name__
        _alert(db, task, run_id, f"{task.name} failed", f"the run failed ({reason})", now)
    store.finish_run(run_id, status, reason, budget.counts, result, now)
    store.checkin(task.id, now)
    return run_id
