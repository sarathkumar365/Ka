"""LLM judge for fuzzy qualities (helpfulness, resume quality): binary PASS or FAIL with a reason."""

import json
from pathlib import Path

from server.agent.adapters import Adapter

PROMPT = """You grade one answer from a personal assistant. Reply with PASS or FAIL on the first
line, then one sentence of reason. Grade only against the rubric.

Rubric: {rubric}

Question: {question}

Answer: {answer}"""


def judge(adapter: Adapter, question: str, answer: str, rubric: str) -> tuple[bool, str]:
    text = adapter.complete(
        [{"role": "user", "content": PROMPT.format(rubric=rubric, question=question, answer=answer)}],
        [],
    ).text or ""
    first, _, rest = text.strip().partition("\n")
    head = first.strip().lower()
    verdict = head.startswith("pass")
    reason = rest.strip() or first.partition(":")[2].strip()
    return verdict, reason


CALIBRATION = Path(__file__).parent / "results" / "calibration.json"


def judge_trusted(path: Path = CALIBRATION, model: str | None = None) -> bool:
    """True once the judge agreed with at least 9 of 10 hand grades, using the current grading model.

    Until then rubric results are "unverified": a judge nobody has checked must not fail or pass a case.
    """
    try:
        data = json.loads(path.read_text())
        if model is None:
            from server.config import load_config

            model = load_config().model_for("grading").model
        total, agree = int(data["total"]), int(data["agree"])
        mixed = int(data["human_pass"]) >= 2 and int(data["human_fail"]) >= 2  # not an always-PASS judge
        return total >= 10 and agree / total >= 0.9 and mixed and data["model"] == model
    except (OSError, ValueError, KeyError, TypeError):
        return False
