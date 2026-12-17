"""POST /api/attachments: one file in, its id out; GET /api/attachments/{id}/content serves it back
to its owner (thumbnails in a reopened chat). The chat call carries the ids."""

from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from server.attachments.ingest import MAX_BYTES, AttachmentError, save_upload
from server.flags import require_flag
from server.store.db import Db

from .deps import get_db

router = APIRouter(prefix="/attachments", dependencies=[Depends(require_flag("attachments"))])


@router.post("")
def upload(request: Request, file: UploadFile = File(...), db: Db = Depends(get_db)):
    name = (file.filename or "file").replace("\\", "/").split("/")[-1][:200] or "file"
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(400, f"{name}: larger than 10 MB")
    try:
        a = save_upload(request.state.cfg, db, name, data, datetime.now())
    except AttachmentError as e:
        raise HTTPException(400, str(e)) from None
    return {"id": a.id, "kind": a.kind, "name": a.name, "size": a.size, "chars": a.chars}


@router.get("/{att_id}/content")
def content(att_id: str, request: Request, db: Db = Depends(get_db)):
    a = db.get_attachment(att_id)
    if a is None:
        raise HTTPException(404, "no such attachment")
    path = request.state.cfg.attachments_dir / a.path
    if not path.is_file():
        raise HTTPException(404, "no such attachment")
    headers = {"Cache-Control": "private, max-age=86400"}
    if a.mime == "text/html":  # an outside page must not render under Ka's own address
        return FileResponse(path, media_type=a.mime, headers=headers, filename=a.name)
    return FileResponse(path, media_type=a.mime, headers=headers)
