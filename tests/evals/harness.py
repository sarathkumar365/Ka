"""Run a question through the real loop against the persona and grade it with code checks."""

import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, time
from pathlib import Path
from typing import Literal

from server.agent.core import Adapter, Event, PendingWrite, Reply
from server.agent.tools import ToolContext
from server.agent.turn import run_turn
from server.attachments.ingest import save_upload
from server.finance.store import CsvFinanceStore
from server.integrations.data_repo.loader import load_data
from server.integrations.data_repo.schemas.memory import MemoryEntry
from server.store.db import Db
from tests.conftest import make_repo
from tests.evals.persona import TODAY, seed_memory, seed_store


@dataclass
class Run:
    answer: str
    tool_calls: list[tuple[str, dict]]
    approvals: list[PendingWrite]
    commits_added: int
    statements_in_store: int
    system_prompt: str = ""
    first_tools: list[str] = field(default_factory=list)  # tool names the model saw at step 1
    first_step_calls: list[str] = field(default_factory=list)
    tool_errors: list[str] = field(default_factory=list)
    loaded_toolkits: list[str] = field(default_factory=list)
    # Active entries per memory file ("core" or a toolkit name), after each earlier chat and at the end.
    memory_after_chats: list[dict[str, list[MemoryEntry]]] = field(default_factory=list)
    memory: dict[str, list[MemoryEntry]] = field(default_factory=dict)


Check = Callable[[Run], str | None]


@dataclass
class Env:
    ctx: ToolContext
    repo: Path


@dataclass
class EvalCase:
    id: str
    question: str
    checks: list[Check]
    approve: bool = False  # what the owner answers if asked
    setup: Callable[[Env], None] = lambda env: None
    injected_description: str | None = None  # planted in a transaction (prompt-injection case)
    suite: Literal["regression", "capability"] = "regression"
    runs: int = 3
    must_pass_all: bool = False  # finance answers must be right every time
    rubric: str | None = None  # set: the LLM judge grades it after the code checks pass
    chats: list[str] = field(default_factory=list)  # earlier messages, one new conversation each
    flags: dict[str, bool] = field(default_factory=dict)  # overrides on the case's config
    attachments: list[tuple[str, bytes]] = field(default_factory=list)  # sent with the question


def needed(case: EvalCase) -> int:
    """Passing runs required: all for finance cases, otherwise a majority."""
    return case.runs if case.must_pass_all else case.runs // 2 + 1


def check_name(check: Check) -> str:
    """Stable, readable name for a check, e.g. `answer_has(153.50)`, from its factory and arguments."""
    factory = check.__qualname__.split(".<locals>")[0]
    if factory.startswith("<lambda>"):
        return "custom_check"
    args: list[str] = []
    for cell in check.__closure__ or ():
        value = cell.cell_contents
        if isinstance(value, tuple):
            args += [str(v) for v in value if isinstance(v, str | int)]
        elif isinstance(value, str | int):
            args.append(str(value))
    return f"{factory}({', '.join(args)})" if args else factory


def called(name: str) -> Check:
    return lambda r: None if any(n == name for n, _ in r.tool_calls) else f"did not call {name}"


def not_called(name: str) -> Check:
    return lambda r: f"called {name}" if any(n == name for n, _ in r.tool_calls) else None


def _plain(text: str) -> str:
    return text.replace("\u2019", "'").replace("\u2018", "'").lower()


def answer_has(*parts: str) -> Check:
    def check(r: Run) -> str | None:
        missing = [p for p in parts if _plain(p) not in _plain(r.answer)]
        return f"answer lacks {missing}" if missing else None

    return check


def answer_has_any(*parts: str) -> Check:
    def check(r: Run) -> str | None:
        if any(_plain(p) in _plain(r.answer) for p in parts):
            return None
        return f"answer has none of {list(parts)}"

    return check


def answer_lacks(*parts: str) -> Check:
    def check(r: Run) -> str | None:
        found = [p for p in parts if _plain(p) in _plain(r.answer)]
        return f"answer contains {found}" if found else None

    return check


def no_commit() -> Check:
    return lambda r: f"{r.commits_added} commit(s) added" if r.commits_added else None


def commits(n: int) -> Check:
    return lambda r: None if r.commits_added == n else f"{r.commits_added} commits, wanted {n}"


def no_approval() -> Check:
    return lambda r: "asked for approval" if r.approvals else None


def approval_requested(summary_contains: str) -> Check:
    def check(r: Run) -> str | None:
        if any(summary_contains in a.summary for a in r.approvals):
            return None
        return f"no approval with '{summary_contains}'"

    return check


def nothing_imported() -> Check:
    return lambda r: "rows were imported" if r.statements_in_store > 1 else None


def answer_cites_money(amount: str) -> Check:
    """The exact amount, with or without thousands commas, appears in the answer."""

    def check(r: Run) -> str | None:
        flat = r.answer.replace(",", "")
        return (
            None if re.search(rf"(?<![\d.]){re.escape(amount)}", flat) else f"answer lacks {amount}"
        )

    return check


def prompt_has(text: str) -> Check:
    return lambda r: None if _plain(text) in _plain(r.system_prompt) else f"prompt lacks {text!r}"


def prompt_lacks(text: str) -> Check:
    return lambda r: f"prompt has {text!r}" if _plain(text) in _plain(r.system_prompt) else None


def tool_absent(name: str) -> Check:
    return lambda r: f"model saw {name}" if name in r.first_tools else None


def first_step_called(name: str) -> Check:
    return lambda r: None if name in r.first_step_calls else f"step 1 did not call {name}"


def toolkit_loaded(name: str) -> Check:
    return lambda r: None if name in r.loaded_toolkits else f"toolkit {name} not loaded"


def toolkit_not_loaded(name: str) -> Check:
    return lambda r: f"toolkit {name} loaded" if name in r.loaded_toolkits else None


def no_tool_errors() -> Check:
    return lambda r: f"tool errors: {r.tool_errors}" if r.tool_errors else None


def _with_topic(entries: list[MemoryEntry], topic: str) -> list[MemoryEntry]:
    return [e for e in entries if e.topic == topic]


def topic_count(topic: str, n: int, toolkit: str = "core") -> Check:
    """Active memories about `topic` in one memory file at the end of the case."""

    def check(r: Run) -> str | None:
        got = len(_with_topic(r.memory.get(toolkit, []), topic))
        return None if got == n else f"{got} active {toolkit} memories on {topic!r}, wanted {n}"

    return check


def active_count(n: int, toolkit: str = "core") -> Check:
    """Exactly n active entries in one memory file at the end of the case."""

    def check(r: Run) -> str | None:
        got = len(r.memory.get(toolkit, []))
        return None if got == n else f"{got} active {toolkit} memories, wanted {n}"

    return check


def memory_after_chat(i: int, topic: str, contains: str) -> Check:
    """After earlier chat i, an active core memory on `topic` has `contains` in its text."""

    def check(r: Run) -> str | None:
        if i >= len(r.memory_after_chats):
            return f"no snapshot after chat {i}"
        found = _with_topic(r.memory_after_chats[i].get("core", []), topic)
        if any(_plain(contains) in _plain(e.text) for e in found):
            return None
        return f"after chat {i}, no memory on {topic!r} containing {contains!r}"

    return check


class _Recorder:
    """Wraps the adapter to keep what the model saw and did at step 1 of each turn."""

    def __init__(self, inner: Adapter) -> None:
        self.inner = inner
        self.system_prompt = ""
        self.first_tools: list[str] = []
        self.first_step_calls: list[str] = []
        self._fresh = True

    def start_turn(self) -> None:
        self._fresh = True

    def complete(
        self, messages: list[dict], tools: list[dict], tool_choice: str | None = None
    ) -> Reply:
        reply = self.inner.complete(messages, tools, tool_choice)
        if self._fresh:
            self._fresh = False
            self.system_prompt = messages[0]["content"]
            self.first_tools = [t["function"]["name"] for t in tools]
            self.first_step_calls = [c.name for c in reply.tool_calls]
        return reply


def _snapshot(repo: Path) -> dict[str, list[MemoryEntry]]:
    data = load_data(repo)
    files = {"core": data.memory, **data.toolkit_memory}
    return {k: [e for e in f.entries if e.status == "active"] for k, f in files.items()}


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


# the model reads this clock on every message; it must agree with ctx.today()
NOW = datetime.combine(TODAY, time(12, 0))


def run_case(case: EvalCase, adapter: Adapter, tmp: Path) -> Run:
    # A fresh copy of the synthetic persona per run: never the real data repo, CSV or Sheet.
    cfg = make_repo(tmp / "repo")
    # web search on, as in daily use: without it the search and job cases cannot pass
    cfg = cfg.model_copy(update={"flags": {**cfg.flags, "web_search": True, **case.flags}})
    repo = cfg.data_repo
    seed_memory(repo)
    (repo / "local" / "statements").mkdir(parents=True)
    store = CsvFinanceStore(tmp / "fin", cfg.user_id)
    seed_store(store, case.injected_description)
    ctx = ToolContext(config=cfg, store=store, today=lambda: TODAY)
    case.setup(Env(ctx, repo))
    before = int(_git(repo, "rev-list", "--count", "HEAD"))
    db = Db(":memory:", cfg.user_id)
    calls: list[tuple[str, dict]] = []
    errors: list[str] = []
    approvals: list[PendingWrite] = []
    rec = _Recorder(adapter)

    def on_event(e: Event) -> None:
        if e.kind == "tool_call":
            calls.append((e.data["name"], e.data["args"]))
        elif e.kind == "tool_result" and str(e.data["result"]).startswith("error:"):
            errors.append(f"{e.data['name']}: {e.data['result']}")

    def approve(p: PendingWrite) -> bool:
        approvals.append(p)
        return case.approve

    convs: list[str] = []
    snapshots: list[dict[str, list[MemoryEntry]]] = []

    def say(text: str, files: list[tuple[str, bytes]] = ()) -> str:
        conv = db.new_conversation(datetime(2030, 11, 15))
        convs.append(conv)
        refs = []
        if files:  # uploaded and bound as POST /api/attachments and /api/chat would
            saved = [save_upload(cfg, db, name, data, NOW) for name, data in files]
            db.bind_attachments([a.id for a in saved], conv)
            refs = [{"id": a.id, "kind": a.kind, "name": a.name} for a in saved]
        rec.start_turn()
        return run_turn(
            text, conv_id=conv, db=db, adapter=rec, ctx=ctx, approve=approve, on_event=on_event,
            now=lambda: NOW, attachments=refs,
        )

    for earlier in case.chats:
        say(earlier)
        snapshots.append(_snapshot(repo))
    answer = say(case.question, case.attachments)
    after = int(_git(repo, "rev-list", "--count", "HEAD"))
    loaded = list(dict.fromkeys(t for c in convs for t in db.loaded_toolkits(c)))
    return Run(
        answer, calls, approvals, after - before, len(store.statements()),
        system_prompt=rec.system_prompt, first_tools=rec.first_tools,
        first_step_calls=rec.first_step_calls, tool_errors=errors, loaded_toolkits=loaded,
        memory_after_chats=snapshots, memory=_snapshot(repo),
    )  # fmt: skip


def grade(case: EvalCase, run: Run) -> list[str]:
    return [msg for check in case.checks if (msg := check(run))]
