from datetime import datetime

import pytest

from server.agent.tools.registry import ToolError, run_tool
from server.store.db import Attachment, Db

NOW = datetime(2031, 4, 5, 12, 0)


@pytest.fixture
def chat_ctx(ctx):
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


def test_read_part_and_search(chat_ctx):
    text = "a" * 8_000 + "b" * 7_990 + "\nrent was 1200 dollars\n" + "c" * 3_000
    doc(chat_ctx, "A-1", text, chat_ctx.conversation_id)
    part = run_tool("files_read", {"attachment_id": "A-1", "part": 2}, chat_ctx)
    assert part["part"] == 2 and part["parts"] == 3 and part["text"] == text[8_000:16_000]
    hits = run_tool("files_search", {"attachment_id": "A-1", "query": "RENT"}, chat_ctx)["hits"]
    assert hits == [{"part": 2, "line": "rent was 1200 dollars"}]
    with pytest.raises(ToolError, match="part must be 1 to 3"):
        run_tool("files_read", {"attachment_id": "A-1", "part": 4}, chat_ctx)


def test_scanned_file_read_says_pages_went_as_images(chat_ctx):
    doc(chat_ctx, "A-4", "", chat_ctx.conversation_id)
    with pytest.raises(ToolError, match="no text"):
        run_tool("files_read", {"attachment_id": "A-4"}, chat_ctx)


def test_file_of_another_chat_is_refused(chat_ctx):
    other = chat_ctx.db.new_conversation(NOW)
    doc(chat_ctx, "A-2", "secret", other)
    doc(chat_ctx, "A-3", "unsent", None)
    for att in ("A-2", "A-3", "A-missing"):
        with pytest.raises(ToolError, match="no such file in this chat"):
            run_tool("files_read", {"attachment_id": att}, chat_ctx)
