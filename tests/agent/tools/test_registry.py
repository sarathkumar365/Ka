from decimal import Decimal

import pytest

from server.agent.tools import registry
from server.agent.tools.registry import ToolError, run_tool, tool
from server.integrations.data_repo.schemas.common import KaModel


class Args(KaModel):
    amount: Decimal


def test_validates_args_serialises_money_and_rejects_unknown(monkeypatch):
    monkeypatch.setattr(registry, "REGISTRY", {})

    @tool("add", "adds", Args, risk="safe")
    def add(args, ctx):
        return {"total": args.amount + Decimal("0.20")}

    assert run_tool("add", {"amount": "0.10"}, None)["total"] == "0.30"
    with pytest.raises(ToolError, match="amount"):
        run_tool("add", {"amount": "x"}, None)
    with pytest.raises(ToolError, match="unknown tool"):
        run_tool("nope", {}, None)


EXPECTED_RISK = {
    "load_toolkit": "safe", "web_search": "safe", "fetch_page": "safe", "read_memory": "safe",
    "remember": "risky", "propose_memory": "risky",
    "files_read": "safe", "files_search": "safe",
    "profile_get": "safe", "profile_work_history": "safe", "profile_search": "safe",
    "profile_search_conversations": "safe", "profile_propose_change": "risky",
    "loops_schedule_task": "risky",
    "jobs_find_postings": "safe",
    "finance_summary": "safe", "finance_coverage": "safe", "finance_search_transactions": "safe",
    "finance_sum_transactions": "safe", "finance_list_statements": "safe",
    "finance_import_statement": "risky",
    "movies_search": "safe", "movies_discover": "safe", "movies_where_to_watch": "safe",
}  # fmt: skip


def test_every_tool_risk_is_reviewed():
    import server.toolkits  # noqa: F401  registers every tool

    assert {t.name: t.risk for t in registry.REGISTRY.values()} == EXPECTED_RISK


def test_only_remember_carries_the_memory_label():
    """The guard refuses a memory tool after outside text; propose_memory is the way out."""
    import server.toolkits  # noqa: F401  registers every tool

    assert {t.name for t in registry.REGISTRY.values() if t.memory} == {"remember"}
