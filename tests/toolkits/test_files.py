from datetime import datetime

import pytest

from server.agent.tools.registry import ToolError, run_tool
from server.store.db import Attachment, Db
from server.toolkits.base import visible_tools

NOW = datetime(2031, 4, 5, 12, 0)


@pytest.fixture
def flagged(ctx):
    ctx.config = ctx.config.model_copy(update={"flags": {"attachments": True}})
    ctx.db = Db(ctx.config.db_path, ctx.config.user_id)
    ctx.conversation_id = ctx.db.new_conversation(NOW)
    return ctx


def doc(ctx, att_id: str, text: str, conv: str | None) -> None:
    folder = ctx.config.attachments_dir
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{att_id}.txt").write_text(text)
    ctx.db.add_attachment(Attachment(
        att_id, None, "document", "r.pdf", "application/pdf", 1, f"{att_id}.pdf", len(text),
        -(-len(text) // 8000), 0, False, NOW.isoformat(),
    ))  # fmt: skip
    if conv:
        ctx.db.bind_attachments([att_id], conv)


def test_read_part_and_search(flagged):
    text = "a" * 8_000 + "b" * 7_990 + "\nrent was 1200 dollars\n" + "c" * 3_000
    doc(flagged, "A-1", text, flagged.conversation_id)
    part = run_tool("files_read", {"attachment_id": "A-1", "part": 2}, flagged)
    assert part["part"] == 2 and part["parts"] == 3 and part["text"] == text[8_000:16_000]
    hits = run_tool("files_search", {"attachment_id": "A-1", "query": "RENT"}, flagged)["hits"]
    assert hits == [{"part": 2, "line": "rent was 1200 dollars"}]
    with pytest.raises(ToolError, match="part must be 1 to 3"):
        run_tool("files_read", {"attachment_id": "A-1", "part": 4}, flagged)


def test_scanned_file_read_says_pages_went_as_images(flagged):
    doc(flagged, "A-4", "", flagged.conversation_id)
    with pytest.raises(ToolError, match="no text"):
        run_tool("files_read", {"attachment_id": "A-4"}, flagged)


def test_file_of_another_chat_is_refused(flagged):
    other = flagged.db.new_conversation(NOW)
    doc(flagged, "A-2", "secret", other)
    doc(flagged, "A-3", "unsent", None)
    for att in ("A-2", "A-3", "A-missing"):
        with pytest.raises(ToolError, match="no such file in this chat"):
            run_tool("files_read", {"attachment_id": att}, flagged)


def test_tools_hidden_while_flag_off(ctx):
    names = {t.name for t in visible_tools(ctx.config, [])}
    assert "files_read" not in names and "files_search" not in names
    on = ctx.config.model_copy(update={"flags": {"attachments": True}})
    assert {"files_read", "files_search"} <= {t.name for t in visible_tools(on, [])}
