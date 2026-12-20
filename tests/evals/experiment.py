"""Run the eval cases as Langfuse experiments.

    KA_LIVE_EVALS=1 uv run python -m tests.evals.experiment [--suite regression|capability]

Langfuse Python SDK (v5, `langfuse>=4.59,<6`, docs checked 27 Nov 2026). Calls used:
- `client.get_dataset("ka-evals")` -> `DatasetClient` (items synced by `langfuse_sync`)
- `dataset.run_experiment(name=, run_name=, description=, task=, evaluators=, max_concurrency=)`
  -> `ExperimentResult` (`item_results`, `dataset_run_url`, `format()`); the experiment runner
  exists, so the dataset-item-run fallback is not needed.
- `task(*, item, **kwargs)` gets a `DatasetItem` (`item.input`) and returns the output.
- evaluators `(*, input, output, expected_output, metadata, **kwargs)` return `Evaluation`
  objects or a list of them (`from langfuse import Evaluation`; fields name, value, comment).
- `ExperimentItemResult.evaluations` is read for the terminal summary and the exit code.

Each dataset item is one case. The task runs the case `case.runs` times with `run_case` and keeps
the runs in memory (a Run holds objects that do not serialise); the evaluators `grade` (code
checks) and `judge` (rubric, only once the judge is calibrated) read them. The SDK is for eval
tooling only; Ka's own tracing stays plain OpenTelemetry. Exit code is non-zero when a regression
case fails or did not finish.
"""

import argparse
import os
import sys
import tempfile
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from server.agent.adapters import build_adapter
from server.agent.core import Adapter, Reply
from server.config import JOB_CATEGORY, load_config
from tests.evals.cases import CASES
from tests.evals.harness import EvalCase, Run, grade, needed, run_case
from tests.evals.judge import judge, judge_trusted
from tests.evals.langfuse_sync import DATASET, NO_KEYS, langfuse_client

CODE = "code_checks"
JUDGE = "judge"
UNVERIFIED = "judge_unverified"


class Costed:
    """Adds up the cost the provider reports for every call."""

    def __init__(self, inner: Adapter) -> None:
        self.inner = inner
        self.cost = Decimal(0)

    def complete(
        self, messages: list[dict], tools: list[dict], tool_choice: str | None = None
    ) -> Reply:
        reply = self.inner.complete(messages, tools, tool_choice)
        self.cost += reply.usage.cost_usd or Decimal(0)
        return reply


@dataclass
class Experiment:
    cases: dict[str, EvalCase]
    chat: Costed
    grader: Costed | None
    trusted: bool
    tmp: Path

    def __post_init__(self) -> None:
        self.runs: dict[str, list[Run]] = {}

    def task(self, *, item: Any, **kwargs: Any) -> dict:
        case = self.cases[item.input["id"]]
        runs = [
            run_case(case, self.chat, self.tmp / case.id / f"run{i}") for i in range(case.runs)
        ]
        self.runs[case.id] = runs
        return {"answers": [r.answer for r in runs], "tool_calls": [r.tool_calls for r in runs]}

    def grade_evaluator(self, *, input: Any, **kwargs: Any) -> list:
        from langfuse import Evaluation

        case = self.cases[input["id"]]
        problems = [grade(case, r) for r in self.runs[case.id]]
        passed = sum(1 for p in problems if not p)
        detail = "; ".join(f"run {i}: {p}" for i, p in enumerate(problems) if p)
        return [
            Evaluation(
                name=CODE, value=passed >= needed(case), comment=detail or "all checks passed"
            ),
            Evaluation(name="code_pass_rate", value=passed / case.runs),
        ]

    def judge_evaluator(self, *, input: Any, **kwargs: Any) -> list:
        from langfuse import Evaluation

        case = self.cases[input["id"]]
        if not case.rubric or self.grader is None:
            return []
        name = JUDGE if self.trusted else UNVERIFIED  # an uncalibrated judge never passes or fails
        try:
            verdicts = [
                judge(self.grader, case.question, r.answer, case.rubric)
                for r in self.runs[case.id]
                if not grade(case, r)  # the judge only grades answers that passed the code checks
            ]
        except Exception as e:  # noqa: BLE001  a dropped evaluation would pass the case silently
            return [Evaluation(name=name, value=False, comment=f"judge error: {e}")]
        if not verdicts:
            return []
        reasons = "; ".join(f"{'PASS' if ok else 'FAIL'}: {why}" for ok, why in verdicts)
        return [Evaluation(name=name, value=all(ok for ok, _ in verdicts), comment=reasons)]

def case_result(case: EvalCase, evals: dict[str, Any]) -> tuple[bool, float]:
    """(passed, pass rate over runs) from the evaluations Langfuse recorded for one case."""
    rate = float(evals.get("code_pass_rate", 0))
    return evals.get(CODE) is True and evals.get(JUDGE) is not False, rate


def unverified(evals: dict[str, Any]) -> str:
    if UNVERIFIED not in evals:
        return ""
    return f"  unverified:{'PASS' if evals[UNVERIFIED] else 'FAIL'}"


def summarize(result: Any, cases: list[EvalCase], cost: Decimal) -> tuple[str, int]:
    """Terminal summary and exit code: 1 when a regression case failed or did not finish."""
    by_id: dict[str, dict[str, Any]] = {}
    for item in result.item_results:
        evals = {e.name: e.value for e in item.evaluations}
        by_id[item.item.input["id"]] = evals
    lines, failed_regression = [], []
    for case in cases:
        if case.id not in by_id:
            lines.append(f"{case.id:8} {case.suite:10} NO RESULT (task failed)")
            ok, rate = False, 0.0
        else:
            ok, rate = case_result(case, by_id[case.id])
            lines.append(f"{case.id:8} {case.suite:10} {'PASS' if ok else 'FAIL'} {rate:4.0%}{unverified(by_id[case.id])}")
        if not ok and case.suite == "regression":
            failed_regression.append(case.id)
    lines.append(f"cost: ${cost:.4f}")
    if failed_regression:
        lines.append(f"regression failures: {', '.join(failed_regression)}")
    return "\n".join(lines), 1 if failed_regression else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tests.evals.experiment")
    parser.add_argument("--suite", choices=["regression", "capability"])
    args = parser.parse_args(argv)
    client = langfuse_client()
    if client is None:
        print(NO_KEYS)
        return 1
    if os.environ.get("KA_LIVE_EVALS") != "1":
        print("set KA_LIVE_EVALS=1 (this calls real models and costs money)")
        return 1
    cases = [c for c in CASES if args.suite in (None, c.suite)]
    cfg = load_config()
    chat = Costed(build_adapter(cfg.model_for("chat")))
    grader = Costed(build_adapter(cfg.model_for(JOB_CATEGORY["eval_judge"])))
    with tempfile.TemporaryDirectory() as tmp:
        exp = Experiment({c.id: c for c in cases}, chat, grader, judge_trusted(), Path(tmp))
        dataset = client.get_dataset(DATASET)
        dataset.items = [i for i in dataset.items if i.input["id"] in exp.cases]
        if not dataset.items:
            print("run langfuse_sync first")
            return 1
        result = dataset.run_experiment(
            name="ka-evals",
            run_name=f"{args.suite or 'all'} {date.today().isoformat()}",
            description="Ka eval cases through the real loop",
            task=exp.task,
            evaluators=[exp.grade_evaluator, exp.judge_evaluator],
            max_concurrency=1,
        )
    client.flush()
    text, code = summarize(result, cases, chat.cost + grader.cost)
    print(text)
    if getattr(result, "dataset_run_url", None):
        print(result.dataset_run_url)
    return code


if __name__ == "__main__":
    sys.exit(main())
