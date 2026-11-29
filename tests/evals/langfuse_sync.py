"""Sync the eval cases to a Langfuse dataset, one item per case id.

    uv run python -m tests.evals.langfuse_sync

Langfuse Python SDK (v5, `langfuse>=4.59,<6`, docs checked 27 Nov 2026). Calls used:
- `Langfuse(public_key=, secret_key=, host=)` client; `client.flush()`
- `client.create_dataset(name=, description=)` creates the dataset (same name returns it)
- `client.create_dataset_item(dataset_name=, id=, input=, expected_output=, metadata=)`:
  upserts when an item with that `id` exists, which is what makes the sync idempotent.
  Item ids must be globally unique, so they are prefixed with the dataset name.
Experiments (`dataset.run_experiment`) live in `tests/evals/experiment.py`.

The SDK is for eval tooling only; Ka's own tracing stays plain OpenTelemetry (server/tracing.py).
"""

import os
import sys
from typing import Any

from server.env import load_env
from tests.evals.cases import CASES
from tests.evals.harness import EvalCase, check_name

DATASET = "ka-evals"
NO_KEYS = "set LANGFUSE_* in .env"


def item_id(case: EvalCase) -> str:
    return f"{DATASET}:{case.id}"


def item_input(case: EvalCase) -> dict[str, Any]:
    return {
        "id": case.id,
        "chats": case.chats,
        "question": case.question,
        "flags": case.flags,
    }


def item_expected(case: EvalCase) -> dict[str, Any]:
    return {"checks": [check_name(c) for c in case.checks], "rubric": case.rubric}


def sync(client: Any, cases: list[EvalCase] = CASES) -> int:
    client.create_dataset(name=DATASET, description="Ka eval cases (synthetic persona)")
    for case in cases:
        client.create_dataset_item(
            dataset_name=DATASET,
            id=item_id(case),
            input=item_input(case),
            expected_output=item_expected(case),
            metadata={"suite": case.suite, "runs": case.runs, "must_pass_all": case.must_pass_all},
        )
    client.flush()
    return len(cases)


def langfuse_client() -> Any | None:
    """A Langfuse client from LANGFUSE_* in .env, or None when keys are missing."""
    load_env()
    public, secret = os.environ.get("LANGFUSE_PUBLIC_KEY"), os.environ.get("LANGFUSE_SECRET_KEY")
    if not public or not secret:
        return None
    from langfuse import Langfuse

    host = os.environ.get("LANGFUSE_BASE_URL") or "http://localhost:3000"
    return Langfuse(public_key=public, secret_key=secret, host=host)


def main() -> int:
    client = langfuse_client()
    if client is None:
        print(NO_KEYS)
        return 1
    print(f"synced {sync(client)} cases to dataset {DATASET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
