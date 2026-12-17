"""Core tools for long attached documents: the model copy shows only an outline, so the model
reads a part, or finds the lines it needs, here. Current conversation only."""

from pydantic import Field

from server.agent.tools.registry import ToolContext, ToolError, tool
from server.attachments.ingest import PART_CHARS
from server.integrations.data_repo.schemas.common import KaModel
from server.store.db import Attachment

MAX_HITS = 20
MAX_LINE = 300


class FilesReadArgs(KaModel):
    attachment_id: str = Field(min_length=1, max_length=40)
    part: int = Field(default=1, ge=1)


class FilesSearchArgs(KaModel):
    attachment_id: str = Field(min_length=1, max_length=40)
    query: str = Field(min_length=2, max_length=200)


def _document(att_id: str, ctx: ToolContext) -> tuple[Attachment, str]:
    a = ctx.db.get_attachment(att_id) if ctx.db is not None else None
    if a is None or a.kind != "document" or a.conversation_id != ctx.conversation_id:
        raise ToolError("no such file in this chat")
    try:
        text = (ctx.config.attachments_dir / f"{a.id}.txt").read_text(encoding="utf-8")
    except OSError:
        raise ToolError("no such file in this chat") from None
    return a, text


@tool(
    "files_read",
    "Read one part (8,000 characters) of a file attached in this chat; the outline in the "
    "message gives its id and number of parts.",
    FilesReadArgs,
    risk="safe",
    untrusted=True,
    flag="attachments",
    activity="Read part of an attached file",
)
def files_read(args: FilesReadArgs, ctx: ToolContext):
    a, text = _document(args.attachment_id, ctx)
    if a.parts == 0:
        raise ToolError("this file has no text (scanned); its pages were sent as images")
    if args.part > a.parts:
        raise ToolError(f"part must be 1 to {a.parts}")
    start = (args.part - 1) * PART_CHARS
    return {
        "name": a.name,
        "part": args.part,
        "parts": a.parts,
        "text": text[start : start + PART_CHARS],
    }


@tool(
    "files_search",
    "Find lines containing a word or phrase in a file attached in this chat (case ignored). "
    "Returns up to 20 lines with their part number; read around a hit with files_read.",
    FilesSearchArgs,
    risk="safe",
    untrusted=True,
    flag="attachments",
    activity="Searched an attached file",
)
def files_search(args: FilesSearchArgs, ctx: ToolContext):
    a, text = _document(args.attachment_id, ctx)
    needle = args.query.lower()
    hits, offset = [], 0
    for line in text.splitlines(keepends=True):
        if needle in line.lower():
            hits.append({"part": offset // PART_CHARS + 1, "line": line.strip()[:MAX_LINE]})
            if len(hits) == MAX_HITS:
                break
        offset += len(line)
    return {"name": a.name, "hits": hits}
