"""POST /api/feedback: a thumb on one of Ka's replies, saved here and scored in Langfuse."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from server.flags import require_flag
from server.store.db import Db
from server.tracing import send_score

from .deps import get_db

router = APIRouter(dependencies=[Depends(require_flag("feedback"))])


class FeedbackBody(BaseModel):
    message_id: int
    rating: Literal["up", "down"]
    note: str | None = Field(default=None, max_length=500)


def _send(db_path, user_id: str, message_id: int) -> None:
    """Sends what is saved now, not what this tap said, so late sends cannot revert a rating.

    A private (finance) chat sends the rating only: its note stays in SQLite."""
    db = Db(db_path, user_id, init_schema=False)
    try:
        current = db.current_feedback(message_id)
    finally:
        db.conn.close()
    if current and current[2]:
        rating, note, trace_id, private = current
        send_score(trace_id, rating, None if private else note)


@router.post("/feedback")
def rate(
    body: FeedbackBody, request: Request, tasks: BackgroundTasks, db: Db = Depends(get_db)
):
    try:
        trace_id = db.set_feedback(body.message_id, body.rating, body.note, datetime.now())
    except KeyError:
        raise HTTPException(404, "no such message") from None
    if trace_id:  # no trace when tracing was off: the rating is still kept
        tasks.add_task(_send, request.app.state.cfg.db_path, db.user_id, body.message_id)
    return {"saved": True}
