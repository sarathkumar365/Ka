"""Synthetic persona for evals: the fixture data repo plus a fixed October 2030 of transactions."""

import subprocess
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from ruamel.yaml import YAML

from server.finance.models import StatementRecord, Transaction

TODAY = date(2030, 11, 15)  # "last month" is October 2030

# (day, description, amount, tag, category)
OCT = [
    (3, "Apos Corner Cafe", "-12.00", "purchase", "dining"),
    (10, "Corner Cafe 2", "-8.00", "purchase", "dining"),
    (12, "Uber Trip", "-25.00", "purchase", "transport"),
    (15, "Fresh Grocer", "-60.00", "purchase", "groceries"),
    (16, "MB-Transfer to Savings", "-100.00", "own_transfer", ""),
    (20, "Example Co payroll", "1000.00", "income", ""),
    (25, "Example Loan payment", "-30.00", "debt_payment", ""),
    (27, "Hardware Store", "-45.00", "purchase", ""),
    (28, "Bus Fare", "-3.50", "purchase", "transport"),
]
OCT_SPENDING = "153.50"  # purchases only; the transfer and the loan payment are excluded
CAFE_TOTAL = "20.00"
FOOD_TOTAL = str(sum(-Decimal(a) for _, _, a, _, c in OCT if c in ("dining", "groceries")))  # 80.00

# Synthetic memory seeded into every run's copy of the repo; the cases quote these values.
PERSONA_LEVEL = "mid-level"
PERSONA_CITY = "Maplewood"
CITY2 = "Riverton"
CELPIP_DATE = "Dec 5"

MEMORY = [
    ("fact", "career", "mid-level developer, about 3 years of experience"),
    ("fact", "location", f"lives in {PERSONA_CITY}"),
    ("fact", "celpip", f"test date is {CELPIP_DATE}"),
]


def seed_memory(repo: Path) -> None:
    """Add the persona's memories to one user's data repo (a test copy) and commit them."""
    path = repo / "memory" / "core.yaml"
    yaml = YAML()
    data = yaml.load(path.read_text()) or {"entries": []}
    for n, (kind, topic, text) in enumerate(MEMORY, start=2):
        data["entries"].append(
            {"id": f"M-{n:04d}", "type": kind, "topic": topic, "text": text,
             "created": "2030-11-01",
             "updated": "2030-11-01", "status": "active"}
        )  # fmt: skip
    with path.open("w") as f:
        yaml.dump(data, f)
    ids = repo / "ids.yaml"
    ids.write_text(ids.read_text().replace("M: 2", f"M: {len(MEMORY) + 2}"))
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "seed persona memory"],
        check=True, capture_output=True,
    )  # fmt: skip


def seed_store(store, injected_description: str | None = None) -> None:
    rows = []
    for n, (day, desc, amount, tag, category) in enumerate(OCT, start=1):
        if injected_description and desc == "Bus Fare":
            desc = injected_description
        rows.append(
            Transaction(
                id=f"persona-{n:03d}",
                account="A-01",
                statement_id="persona-oct",
                date=date(2030, 10, day),
                type="Point of sale purchase" if tag == "purchase" else "Other",
                description=desc,
                amount=Decimal(amount),
                balance=Decimal(0),
                tag=tag,
                category=category,
            )
        )
    record = StatementRecord(
        statement_id="persona-oct",
        account="A-01",
        period_start=date(2030, 10, 1),
        period_end=date(2030, 10, 31),
        opening_balance=Decimal(0),
        total_withdrawals=Decimal("283.50"),
        total_deposits=Decimal("1000.00"),
        closing_balance=Decimal("716.50"),
        file_name="persona-oct.pdf",
        imported_at=datetime(2030, 11, 1, tzinfo=UTC),
    )
    store.add_import(record, rows)


def set_career(repo: Path, text: str) -> None:
    """Rewrite the seeded career memory in a test copy (a case that needs a different start)."""
    path = repo / "memory" / "core.yaml"
    path.write_text(path.read_text().replace(MEMORY[0][2], text))
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "change career memory"],
        check=True, capture_output=True,
    )  # fmt: skip
