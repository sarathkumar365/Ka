"""Check the LLM judge against the owner's hand grades. Its grades count only after 9 of 10 agree.

hand_grades.jsonl (tests/evals/calibration/) holds one JSON object per line, synthetic persona
answers only: {"case": "E-101", "question": ..., "answer": ..., "pass": true|false|null}.
The rubric comes from the case, so editing a rubric never needs the file touched.

  uv run python -m tests.evals.calibrate --collect   # live: run each style case once, append
                                                     # entries with "pass": null for the owner
  (owner edits hand_grades.jsonl: set "pass" to true or false for each entry)
  uv run python -m tests.evals.calibrate             # live: judge graded entries, write
                                                     # results/calibration.json
"""

import json
import sys
import tempfile
from pathlib import Path

from tests.evals.judge import CALIBRATION

HAND_GRADES = Path(__file__).parent / "calibration" / "hand_grades.jsonl"


def load(path: Path = HAND_GRADES) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def score(entries: list[dict], verdict) -> dict:
    """verdict(entry) -> bool. Entries the owner has not graded yet are skipped."""
    graded = [e for e in entries if isinstance(e.get("pass"), bool)]
    return {
        "agree": sum(1 for e in graded if verdict(e) == e["pass"]),
        "total": len(graded),
        "human_pass": sum(1 for e in graded if e["pass"]),
        "human_fail": sum(1 for e in graded if not e["pass"]),
    }


def collect(path: Path = HAND_GRADES) -> int:
    from server.agent.adapters import build_adapter
    from server.config import load_config
    from server.env import load_env
    from tests.evals.cases_style import STYLE_CASES
    from tests.evals.harness import run_case

    load_env()
    adapter = build_adapter(load_config().model_for("chat"))
    with path.open("a") as f, tempfile.TemporaryDirectory() as tmp:
        for case in STYLE_CASES:
            run = run_case(case, adapter, Path(tmp) / case.id)
            row = {"case": case.id, "question": case.question, "answer": run.answer, "pass": None}
            f.write(json.dumps(row) + "\n")
    return len(STYLE_CASES)


def calibrate(path: Path = HAND_GRADES, out: Path = CALIBRATION) -> dict:
    from server.agent.adapters import build_adapter
    from server.config import load_config
    from server.env import load_env
    from tests.evals.cases_style import STYLE_CASES
    from tests.evals.judge import judge

    load_env()
    model = load_config().model_for("grading")
    adapter = build_adapter(model)
    rubrics = {c.id: c.rubric for c in STYLE_CASES}
    result = score(
        load(path), lambda e: judge(adapter, e["question"], e["answer"], rubrics[e["case"]])[0]
    ) | {"model": model.model}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result))
    return result


def main() -> int:
    if "--collect" in sys.argv:
        print(f"appended {collect()} answers; set \"pass\" on each line of {HAND_GRADES}")
        return 0
    result = calibrate()
    print(f"judge agrees with {result['agree']}/{result['total']} hand grades ({result['model']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
