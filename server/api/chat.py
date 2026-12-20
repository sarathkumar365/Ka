"""POST /api/chat streams one turn as SSE; POST /api/approvals/{id} answers a write approval."""

import json
import logging
import queue
import threading
import time
from datetime import datetime
from time import monotonic

import anyio
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from server.agent.core import SOMETHING_WENT_WRONG, AdapterError, Event, PendingWrite
from server.agent.tools import ToolContext
from server.agent.turn import run_turn
from server.config import Effort, ModelChoice
from server.finance.store import CsvFinanceStore
from server.flags import is_on
from server.store.db import Db, DuplicateMessage, NotEditable, TooManyTurns, TurnBusy
from server.usage import limited

from .describe import describe_call
from .models import effective_choice, requested_choice

router = APIRouter()
MAX_TURNS = 2  # chat turns one account may run at once; each holds a worker thread
log = logging.getLogger(__name__)
GENERIC_ERROR = SOMETHING_WENT_WRONG
DELTA_EVERY = 0.05  # seconds: streamed text leaves at most about 20 times a second
MAX_TEXT = 8000
TOO_LONG = "That message is too long (8,000 characters at most). Attach it as a file instead."
IDLE = object()  # DeltaJoiner.next: nothing yet; the caller checks the client is still there


class DeltaJoiner:
    """Reads the turn's event queue for the browser. Streamed text is joined, one frame per
    DELTA_EVERY at most (one per piece would flood a phone), and held text goes out when that
    time is up even if nothing follows it. Any other event sends the held text first."""

    def __init__(self, out: queue.Queue) -> None:
        self.out = out
        self.held: list[str] = []
        self.since = 0.0
        self.next_item = None

    def _take(self):
        frame = ("delta", {"text": "".join(self.held)})
        self.held.clear()
        return frame

    def next(self, poll: float = 1.0):
        """The next frame, None at the end, or IDLE after `poll` seconds with nothing to send."""
        if self.next_item is not None:
            item, self.next_item = self.next_item, None
            return item
        while True:
            wait = max(0.0, DELTA_EVERY - (monotonic() - self.since)) if self.held else poll
            try:
                item = self.out.get(timeout=wait)
            except queue.Empty:
                return self._take() if self.held else IDLE
            if item is not None and item[0] == "delta":
                if not self.held:
                    self.since = monotonic()
                self.held.append(item[1]["text"])
                if monotonic() - self.since >= DELTA_EVERY:  # a steady stream still goes out
                    return self._take()
                continue
            if self.held:  # the text before this event goes first
                self.next_item = item
                return self._take()
            return item


class ChatBody(BaseModel):
    conversation_id: str | None = None
    text: str = ""
    attachments: list[str] = Field(default=[], max_length=4)  # ids from POST /api/attachments
    # made by the browser per message; a repeat is refused, so a resend never runs twice
    client_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{8,64}$")
    # a user message of this chat to replace: it and everything after it are superseded
    edit_of: int | None = Field(default=None, ge=1)

    # the picker's choice for this chat; ignored while the picker is off (api/models.py)
    model: str | None = Field(default=None, max_length=200)
    effort: Effort | None = None

    @field_validator("text")
    @classmethod
    def _not_too_long(cls, v: str) -> str:
        if len(v) > MAX_TEXT:
            raise ValueError(TOO_LONG)
        return v

    @model_validator(mode="after")
    def _something_to_send(self):
        if not self.text.strip() and not self.attachments:
            raise ValueError("a message needs text or an attachment")
        if self.edit_of is not None and not self.conversation_id:
            raise ValueError("edit_of needs a conversation_id")
        return self


class ApprovalBody(BaseModel):
    approve: bool


def frame(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, default=str)}\n\n"


def _outcome(result: str) -> str:
    if result.startswith("user declined"):
        return " You declined it."
    if result.startswith("blocked:"):
        return " It was blocked after untrusted content."
    if result.startswith(("failed", "error")):
        return " It did not go through."
    return " You approved it."


def _end_turn(db: Db | None, cfg, conv_id: str) -> None:
    """Free the chat for its next message. Tried twice: a row left behind would answer every
    later send with 409 until a restart (a write lock held past sqlite's 5 s wait)."""
    for attempt in (1, 2):
        fresh = db is None or attempt == 2
        closer = Db(cfg.db_path, cfg.user_id, init_schema=False) if fresh else db
        try:
            closer.end_turn(conv_id)
            return
        except Exception:
            log.exception("could not end the turn of %s (attempt %d)", conv_id, attempt)
        finally:
            if fresh:
                closer.conn.close()
        if attempt == 1:
            time.sleep(0.5)


@router.post("/chat")
def chat(body: ChatBody, request: Request):
    state = request.app.state
    cfg = request.state.cfg  # the signed-in user's config
    probe = Db(cfg.db_path, cfg.user_id)
    refs: list[dict] = []
    try:
        if body.conversation_id and not probe.conversation_exists(body.conversation_id):
            raise HTTPException(404, "no such conversation")
        if body.attachments:
            # checked before a conversation exists: a failed call must not leave an empty chat
            for att_id in body.attachments:
                a = probe.get_attachment(att_id)
                if a is None or a.conversation_id not in (None, body.conversation_id):
                    raise HTTPException(404, "no such attachment")
                refs.append({"id": a.id, "kind": a.kind, "name": a.name})
        user: dict = {"role": "user", "content": body.text}
        if refs:  # references only; the model copy adds the files (server/attachments)
            user["attachments"] = refs
        # one transaction: chat, message, file links and the running-turn row, or nothing
        try:
            conv_id, message_id = probe.start_turn(
                body.conversation_id, user, body.client_id, body.attachments, datetime.now(),
                MAX_TURNS,
                lambda stored: requested_choice(
                    cfg, state.catalog, stored, body.model, body.effort
                ),
                edit_of=body.edit_of,
            )  # fmt: skip
        except TurnBusy:
            raise HTTPException(409, "a turn is already running in this conversation") from None
        except DuplicateMessage:
            raise HTTPException(409, "This message was already sent.") from None
        except TooManyTurns:
            raise HTTPException(
                429, "Another chat is still answering. Try again in a moment."
            ) from None
        except NotEditable:
            raise HTTPException(404, "That message can't be edited.") from None
        except KeyError:  # claimed by another chat between the check and now
            raise HTTPException(404, "no such attachment") from None
    finally:
        probe.conn.close()

    out: queue.Queue = queue.Queue()
    cancelled = threading.Event()
    open_ids: list[str] = []

    def approve(p: PendingWrite) -> bool:
        if cancelled.is_set():
            return False
        approval_id = state.broker.request(cfg.user_id)
        open_ids.append(approval_id)
        if cancelled.is_set():  # the stream closed between the check above and now
            state.broker.resolve(approval_id, False)
        out.put(("approval", {"approval_id": approval_id, "summary": p.summary, "diff": p.diff}))
        return state.broker.wait(approval_id, state.approval_timeout) and not cancelled.is_set()

    def work() -> None:
        db: Db | None = None
        last_args: dict = {}
        out.put(("conversation", {"id": conv_id, "message_id": message_id}))

        def on_event(e: Event) -> None:
            nonlocal last_args
            if e.kind == "delta":  # joined by DeltaJoiner on the way out
                out.put(("delta", {"text": e.data["text"]}))
            elif e.kind == "draft_end":
                out.put(("draft_end", {}))
            elif e.kind == "tool_call":
                last_args = e.data["args"]
                out.put(("tool_call", e.data))
            elif e.kind == "tool_result":
                out.put(("tool_result", e.data))
                kind, text = describe_call(e.data["name"], last_args, e.data["result"])
                if kind == "change":
                    text += _outcome(e.data["result"])
                assert db is not None
                db.add_activity(kind, text, datetime.now(), conv_id)
            elif e.kind in ("answer", "stopped"):
                out.put((e.kind, e.data))

        try:
            db = Db(cfg.db_path, cfg.user_id)
            # read after the claim: only a turn claim changes it, and this chat holds the claim
            choice = effective_choice(cfg, state.catalog, db.chat_choice(conv_id))
            factory = state.adapter_factory
            adapter = limited(
                cfg, factory() if choice == ModelChoice(None, None) else factory(choice=choice)
            )
            ctx = ToolContext(
                config=cfg, store=CsvFinanceStore(cfg.finance_dir, cfg.user_id), db=db,
                wrap_adapter=lambda a: limited(cfg, a), catalog=state.catalog,
            )  # fmt: skip
            run_turn(
                body.text,
                conv_id=conv_id,
                db=db,
                adapter=adapter,
                ctx=ctx,
                approve=approve,
                on_event=on_event,
                attachments=refs,
                message_saved=True,
                stream=is_on(cfg, "streaming"),
            )
        except AdapterError as e:
            log.warning("chat turn failed: %s", e)  # the detail stays here, never in the browser
            if db:
                db.add_activity(
                    "error", f"The model could not answer: {e.user_text}", datetime.now(), conv_id
                )
            out.put(("error", {"message": e.user_text}))
        except Exception:  # never leak internals to the browser
            log.exception("chat turn failed")
            out.put(("error", {"message": GENERIC_ERROR}))
        finally:
            try:
                _end_turn(db, cfg, conv_id)
                if db:
                    db.conn.close()
            finally:  # the stream always ends, even if freeing the chat failed
                out.put(("done", {}))
                out.put(None)

    threading.Thread(target=work, daemon=True).start()

    async def stream():
        joiner = DeltaJoiner(out)
        try:
            while True:
                # short polls so a closed connection cancels us within a second
                item = await anyio.to_thread.run_sync(joiner.next)
                if item is IDLE:
                    continue
                if item is None:
                    break
                yield frame(*item)
        finally:  # client gone: stop waiting on any open approval
            cancelled.set()
            state.broker.cancel_all(list(open_ids))

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/approvals/{approval_id}")
def answer_approval(approval_id: str, body: ApprovalBody, request: Request):
    if not request.app.state.broker.resolve(approval_id, body.approve, request.state.user_id):
        raise HTTPException(404, "no such open approval")
    return {"ok": True}
