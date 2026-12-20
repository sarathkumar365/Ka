import json
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request

from server.agent.core import BUDGET_SKIPPED, STEP_SKIPPED
from server.store.db import Db

from .deps import get_db
from .models import effective_choice

router = APIRouter()


@router.get("/conversations")
def list_conversations(db: Db = Depends(get_db)):
    return [asdict(r) for r in db.list_conversations()]


@router.get("/conversations/{conv_id}")
def get_conversation(conv_id: str, request: Request, db: Db = Depends(get_db)):
    if not db.conversation_exists(conv_id):
        raise HTTPException(404, "no such conversation")
    items = to_items(
        db.messages(conv_id), db.assistant_ids(conv_id), db.feedback_for(conv_id),
        db.user_ids(conv_id),
    )  # fmt: skip
    choice = effective_choice(request.state.cfg, request.app.state.catalog, db.chat_choice(conv_id))
    return {"id": conv_id, "items": items, "model": choice.model, "effort": choice.effort}


def to_items(
    messages: list[dict],
    ids: list[int] | None = None,
    feedback: dict | None = None,
    user_ids: list[int] | None = None,
) -> list[dict]:
    """Stored OpenAI-format messages -> UI items; a tool call and its result become one item."""
    results = {m["tool_call_id"]: m["content"] for m in messages if m["role"] == "tool"}
    items: list[dict] = []
    ids, users, feedback = iter(ids or []), iter(user_ids or []), feedback or {}
    for m in messages:
        if m["role"] == "user":
            user_id = next(users, None)  # every user row takes one, shown or not
            if not (m.get("content") or m.get("attachments")):
                continue
            item = {"kind": "user", "text": m.get("content") or "", "id": user_id}
            if m.get("attachments"):
                item["attachments"] = m["attachments"]
            items.append(item)
        elif m["role"] == "assistant":
            message_id = next(ids, None)  # assistant rows and ids are in the same order
            # The model wrote its text before asking for tools: keep that order, or text beside
            # the last tool call would draw after the steps on reload.
            if m.get("content"):
                items.append(
                    {
                        "kind": "assistant",
                        "text": m["content"],
                        "id": message_id,
                        "feedback": feedback.get(message_id),
                    }
                )
            for c in m.get("tool_calls") or []:
                result = results.get(c["id"])
                if result in (STEP_SKIPPED, BUDGET_SKIPPED):
                    continue  # never ran, never shown live; the model still sees it in the history
                fn = c["function"]
                try:
                    args = json.loads(fn["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                items.append({"kind": "tool", "name": fn["name"], "args": args, "result": result})
    return items
