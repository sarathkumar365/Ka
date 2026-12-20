"""A fresh data folder with one demo account and made-up content, for the component-sheet shots.

Nothing here reads real data: the folder is built from the starter files plus the generic text
below. The password is generated per run, returned to the caller and never written down.
"""

import json
import secrets
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from server.auth.users import create_user
from server.config import load_config
from server.loops.tasks import RunCounts, ScheduledTask, TaskStore
from server.store.db import Db
from server.users import start_user_space, user_config

USERNAME = "demo"


@dataclass(frozen=True)
class DemoLogin:
    username: str
    password: str
    config_path: Path
    data_repo: Path


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _call(call_id: str, name: str, args: dict) -> dict:
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
        ],
    }


def _result(call_id: str, content: str) -> dict:
    return {"role": "tool", "tool_call_id": call_id, "content": content}


HIKE_ANSWER = """Here is a simple plan for the weekend.

**Saturday:** the ridge loop, about 12 km, with a long lunch at the lake.

**Sunday:** a short walk to the waterfall, home by mid-afternoon.

To keep the trail list handy, this prints the distances:

```python
legs = {"ridge loop": 12.0, "waterfall walk": 4.5}
print(sum(legs.values()), "km in total")
```

Pack water, a rain layer and snacks."""


def _chats(db: Db, now: datetime) -> None:
    first = now - timedelta(hours=3)
    cid = db.new_conversation(first)
    steps = [
        {"role": "user", "content": "Plan a weekend hike near the lakes"},
        _call("c1", "web_search", {"query": "weekend hikes near the lakes"})
        | {"content": "I will look up trails first."},
        _result("c1", json.dumps([{"title": "Ridge loop", "url": "https://example.test/ridge"}])),
        _call("c2", "fetch_page", {"url": "https://example.test/ridge"}),
        _result("c2", "Ridge loop: 12 km, moderate, lake views."),
        {"role": "assistant", "content": HIKE_ANSWER},
    ]
    for k, m in enumerate(steps):
        db.add_message(cid, m, first + timedelta(seconds=20 * k))
    second = now - timedelta(days=1)
    cid2 = db.new_conversation(second)
    for k, m in enumerate(
        [
            {"role": "user", "content": "Remember that I like morning walks"},
            _call("c3", "propose_memory", {"text": "Likes morning walks", "type": "preference"}),
            _result("c3", json.dumps({"queued": True})),
            {"role": "assistant", "content": "Noted. It is waiting in Pending for your approval."},
        ]
    ):
        db.add_message(cid2, m, second + timedelta(seconds=15 * k))


def _pending(db: Db, now: datetime) -> None:
    db.add_pending(
        "memory",
        {"type": "preference", "text": "Prefers morning walks", "replaces": None,
         "toolkit": "core", "topic": None},
        "Pasted memory export from Assistant", now, "prefers morning walks",
    )  # fmt: skip
    db.add_pending(
        "tool_write",
        {"tool": "profile_propose_change", "args": {}, "summary": "Change the city to Springfield",
         "diff": "city: Riverton -> Springfield", "run_id": None, "after_untrusted": False,
         "task_id": None},
        "loop", now,
    )  # fmt: skip
    db.add_pending(
        "statement",
        {"file": "demo-statement.pdf", "path": "", "statement_id": "DEMO-2026-11",
         "account": "Demo Chequing", "period_start": "2026-11-01", "period_end": "2026-11-30",
         "rows": 42, "money_in": "3200.00", "money_out": "2870.45", "checks": [],
         "unknown_merchants": 2, "already_imported": False},
        "drive", now, "drive:demo-1",
    )  # fmt: skip


def _loops(db: Db, now: datetime) -> None:
    store = TaskStore(db)
    specs = [
        ("Monthly budget check", "active", {"type": "cron", "hour": 9, "minute": 0},
         "Look at last month's spending and note anything unusual."),
        ("Weekend hike ideas", "paused", {"type": "cron", "hour": 8, "minute": 30, "day_of_week": "fri"},
         "Suggest two trails for the weekend."),
    ]  # fmt: skip
    for name, status, trigger, brief in specs:
        task = ScheduledTask(
            name=name, kind="agent", trigger=trigger, brief=brief, status=status, created_by="ui"
        )
        tid = store.add(task, now - timedelta(days=9))
        for k, outcome in enumerate(("ok", "ok", "failed")):
            at = now - timedelta(days=3 - k)
            run = store.start_run(tid, at)
            counts = RunCounts(model_calls=3, tool_calls=2)
            store.finish_run(
                run, outcome, "" if outcome == "ok" else "model_calls limit reached", counts, {},
                at + timedelta(seconds=40),
            )  # fmt: skip


def _activity(db: Db, now: datetime) -> None:
    for minutes, kind, text in [
        (300, "loop", "Ran Monthly budget check: 3 model calls"),
        (200, "extraction", "Extracted today: nothing new"),
        (90, "pending", "Saved: Likes long lunches by the lake"),
        (45, "pending", "Did not save: a guess about the weather. You rejected it."),
    ]:
        db.add_activity(kind, text, now - timedelta(minutes=minutes))


def open_db(root: Path, username: str) -> Db:
    """The demo account's Db, found by username in the folder `seed` built."""
    cfg = load_config(root / "config.yaml")
    sysdb = Db.system(cfg.db_path)
    try:
        row = sysdb.conn.execute("select id from users where username=?", (username,)).fetchone()
    finally:
        sysdb.conn.close()
    return Db(cfg.db_path, row[0])


def seed(root: Path) -> DemoLogin:
    """Build `root/data` (a git repo with one account) and `root/config.yaml` for it."""
    root.mkdir(parents=True, exist_ok=True)
    repo = root / "data"
    repo.mkdir()
    (repo / ".gitignore").write_text("local/\n.ka.lock\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "demo@example.test")
    _git(repo, "config", "user.name", "Demo")
    config_path = root / "config.yaml"
    config_path.write_text(
        f"data_repo: {repo}\n"
        "flags: {}\n"
        "models:\n"
        "  chat: {provider: openrouter, model: demo/model}\n"
    )
    cfg = load_config(config_path)
    password = secrets.token_urlsafe(18)
    now = datetime.now().replace(microsecond=0)
    sysdb = Db.system(cfg.db_path)
    try:
        user_id = create_user(sysdb, USERNAME, password, now)
        sysdb.set_state("signup_closed", "1")
    finally:
        sysdb.conn.close()
    start_user_space(cfg, user_id)
    db = Db(cfg.db_path, user_id)
    try:
        _chats(db, now)
        _pending(db, now)
        _loops(db, now)
        _activity(db, now)
    finally:
        db.conn.close()
    return DemoLogin(USERNAME, password, config_path, user_config(cfg, user_id).data_repo)
