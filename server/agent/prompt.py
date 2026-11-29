"""System prompt: principles from prompt.md, today's date, a short core profile, the toolkit
index, guardrails and core memory. Toolkit instructions and memory arrive with load_toolkit,
so this text stays the same for the whole chat (and caches well)."""

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Protocol

from server.integrations.data_repo.loader import KaData
from server.memory.topics import CORE_TOPICS, memory_line

RULES = (Path(__file__).parent / "prompt.md").read_text()
WEB_RULES = (Path(__file__).parent.parent / "toolkits" / "core" / "web.md").read_text()


class Listed(Protocol):
    name: str
    description: str
    not_for: str


def build_system_prompt(
    data: KaData, today: date, toolkits: Sequence[Listed] = (), core_tools: Sequence[str] = ()
) -> str:
    p = data.profile
    active = [m for m in data.memory.entries if m.status == "active"]
    profile = [f"Name: {p.name}"]
    if p.location:
        where = ", ".join(x for x in (p.location.city, p.location.region, p.location.country) if x)
        if where:
            profile.append(f"Location: {where}")
    if p.timezone:
        profile.append(f"Time zone: {p.timezone}")
    prefs = [f"{m.text} ({m.id})" for m in active if m.type == "preference"]
    if prefs:
        profile.append("Main preferences: " + "; ".join(prefs))
    guardrails = [
        f"- {g.id} [{g.kind}, scope {g.scope}]: {g.text}" + (f" ({g.reason})" if g.reason else "")
        for g in data.guardrails.rules
    ] or ["- none"]
    shown = [m for m in active if m.type != "preference" and (m.topic is None or m.topic in CORE_TOPICS)]
    memory = [memory_line(m) for m in shown] or ["- none"]
    others = sorted({m.topic for m in active if m.topic and m.topic not in CORE_TOPICS})
    if others:
        memory.append("Other memory topics (read_memory): " + ", ".join(others))
    index = [
        f"- {t.name}: {t.description}" + (f" Not for: {t.not_for}" if t.not_for else "")
        for t in toolkits
    ] or ["- none"]
    return "\n\n".join(
        [
            RULES.strip(),
            *([WEB_RULES.strip()] if "web_search" in core_tools else []),
            f"Today is {today:%A} {today.isoformat()}.",
            "About the owner:\n" + "\n".join(profile),
            "Always-on tools: " + (", ".join(core_tools) or "none") + "; toolkits below add more.",
            "Toolkits you can load with load_toolkit:\n" + "\n".join(index),
            "Guardrails (always obey):\n" + "\n".join(guardrails),
            "What you remember about the owner:\n" + "\n".join(memory),
        ]
    )
