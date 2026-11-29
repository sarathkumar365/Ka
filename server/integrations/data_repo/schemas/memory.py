from typing import Literal

from pydantic import Field, model_validator

from .common import KaModel, PartialDate, require_unique


class MemoryEntry(KaModel):
    id: str = Field(pattern=r"^M-\d{4}$")
    type: Literal["fact", "preference", "rule"]
    text: str
    source: str | None = None
    created: PartialDate
    updated: PartialDate
    status: Literal["active", "retired"] = "active"
    replaced_by: str | None = None
    topic: str | None = Field(default=None, pattern=r"^[a-z][a-z_]{1,30}$")  # one active entry each


class MemoryFile(KaModel):
    entries: list[MemoryEntry] = []

    @model_validator(mode="after")
    def _unique(self):
        require_unique([e.id for e in self.entries], "memory")
        require_unique([t for t in (e.topic for e in self.active()) if t], "active memory topic")
        return self

    def active(self) -> list[MemoryEntry]:
        return [e for e in self.entries if e.status == "active"]

    def active_by_topic(self) -> dict[str, MemoryEntry]:
        return {e.topic: e for e in self.active() if e.topic}
