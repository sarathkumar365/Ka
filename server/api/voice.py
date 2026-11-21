"""POST /api/voice/transcribe: one recorded clip in, its text out. The chat flow sends the text."""

from datetime import datetime, timedelta

import anyio
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from server.auth.ratelimit import LoginLimiter
from server.flags import require_flag
from server.voice.clean import clean_transcript
from server.voice.transcribe import TranscribeError, TranscribeRefused, file_name_for

from .deps import get_user

router = APIRouter(prefix="/voice", dependencies=[Depends(require_flag("voice"))])
MAX_AUDIO = 10 * 1024 * 1024
MIN_AUDIO = 1024  # anything smaller is a tap, not speech
PER_WINDOW = 30  # transcriptions per account per window; caps cost if something loops
WINDOW = timedelta(minutes=10)


def _limiter(request: Request) -> LoginLimiter:
    limits = request.app.state.limits
    if "voice" not in limits:
        limits["voice"] = LoginLimiter(PER_WINDOW, WINDOW)
    return limits["voice"]


@router.post("/transcribe")
async def transcribe(request: Request, audio: UploadFile = File(...)):
    user = get_user(request)
    if not _limiter(request).allow(user, datetime.now()):
        raise HTTPException(429, "Too many voice messages. Wait a few minutes.")
    mime = audio.content_type or ""
    if file_name_for(mime) is None:
        raise HTTPException(400, "Unsupported audio type.")
    data = await audio.read(MAX_AUDIO + 1)
    if len(data) < MIN_AUDIO:
        raise HTTPException(400, "The recording is empty.")
    if len(data) > MAX_AUDIO:
        raise HTTPException(413, "The recording is too long.")
    try:
        transcriber = request.app.state.transcriber_factory(request.state.cfg)
    except TranscribeError as e:
        raise HTTPException(503, str(e)) from e
    try:
        text = await anyio.to_thread.run_sync(transcriber.transcribe, data, mime)
    except TranscribeRefused as e:
        raise HTTPException(503, str(e)) from e  # the phone drops the clip and shows why
    except TranscribeError as e:
        raise HTTPException(502, str(e)) from e
    cleaned = clean_transcript(text)
    if cleaned is None:
        raise HTTPException(422, "Didn't catch that.")
    return {"text": cleaned}
