"""Check, store and read one uploaded file (flag attachments). Uploads are untrusted: images are
decoded and re-encoded, documents are read in the sandbox."""

import io
import math
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from server.config import Config
from server.intake.readers import SUPPORTED, IntakeError, is_statement, read_document
from server.sandbox import SandboxError, run_limited
from server.store.db import Attachment, Db

from .tables import read_table

MAX_BYTES = 10 * 1024 * 1024
MAX_SIDE = 2048  # long side of a stored image or a rendered PDF page
PART_CHARS = 8_000  # one files_read part
MAX_PAGE_IMAGES = 4  # pages of a scanned PDF sent as images
STALE = timedelta(hours=24)  # an upload never sent in a message is deleted after this
IMAGE_SUFFIXES = {
    ".jpg", ".jpeg", ".mpo", ".png", ".webp", ".heic", ".heif", ".gif", ".bmp", ".tif", ".tiff",
    ".avif",
}  # fmt: skip
TABLE_SUFFIXES = {".csv", ".tsv", ".xlsx"}
DOCUMENT_SUFFIXES = set(SUPPORTED) | TABLE_SUFFIXES
# What a phone or a computer saves a picture as. MPO is a JPEG with extra frames (portrait and
# multi-shot photos); HEIF is the iPhone's HEIC, read through pillow-heif. Multi-frame files keep
# their first frame. Everything is stored as PNG (transparency) or JPEG.
IMAGE_FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF", "BMP", "TIFF", "AVIF", "HEIF"}
MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".rtf": "application/rtf",
    ".html": "text/html",
    ".htm": "text/html",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".tsv": "text/tab-separated-values",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class AttachmentError(Exception):
    """Message is safe to show the owner."""


def _suffix(name: str) -> str:
    return "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _image(name: str, data: bytes) -> tuple[bytes, str, str]:
    """Decoded and re-saved: drops EXIF (GPS included) and anything hidden after the pixels."""
    import pillow_heif
    from PIL import Image, ImageOps, UnidentifiedImageError

    pillow_heif.register_heif_opener()  # runs in a fresh sandbox process: register every time
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            probe.verify()
        if fmt not in IMAGE_FORMATS:
            raise AttachmentError(f"{name}: unsupported image type")
        with Image.open(io.BytesIO(data)) as img:
            img.seek(0)
            # PNG stays PNG (screenshots keep sharp text), as does anything with transparency
            lossless = (
                fmt == "PNG" or img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
            )
            img = ImageOps.exif_transpose(img)
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            if lossless:
                if img.mode not in ("RGB", "RGBA", "L", "LA"):
                    img = img.convert("RGBA")  # palette and 16-bit modes
                img.save(out, "PNG")
                return out.getvalue(), "image/png", ".png"
            img.convert("RGB").save(out, "JPEG", quality=85)
            return out.getvalue(), "image/jpeg", ".jpg"
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        # SyntaxError: Pillow's verify() on a damaged PNG chunk
        raise AttachmentError(f"{name}: unsupported image type") from None


def _render_pages(path: Path, out_dir: Path, att_id: str) -> int:
    """First MAX_PAGE_IMAGES pages of a PDF as JPEG (runs in the sandbox)."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(path))
    try:
        count = min(len(pdf), MAX_PAGE_IMAGES)
        for n in range(count):
            page = pdf[n]
            width, height = page.get_size()
            scale = min(MAX_SIDE / max(width, height), 2.0)
            image = page.render(scale=scale).to_pil().convert("RGB")
            image.save(out_dir / f"{att_id}-p{n + 1}.jpg", "JPEG", quality=85)
        return count
    finally:
        pdf.close()


def _document(path: Path) -> str:
    if path.suffix.lower() in TABLE_SUFFIXES:
        try:
            return run_limited(read_table, path)
        except SandboxError as e:
            raise AttachmentError(f"{path.name}: {e}") from None
        except Exception as e:  # noqa: BLE001  a broken spreadsheet raises many types
            raise AttachmentError(f"{path.name}: could not be read ({type(e).__name__})") from None
    try:
        return read_document(path, allow_empty=True)
    except IntakeError as e:
        raise AttachmentError(str(e)) from None


def _remove(folder: Path, att_id: str) -> None:
    for f in folder.glob(f"{att_id}*"):
        f.unlink(missing_ok=True)


def save_upload(cfg: Config, db: Db, name: str, data: bytes, now: datetime) -> Attachment:
    """Check and store one upload; raises AttachmentError with a message for the owner."""
    folder = cfg.attachments_dir
    folder.mkdir(parents=True, exist_ok=True)
    for stale in db.delete_stale_unbound(now - STALE):
        _remove(folder, Path(stale).stem.split("-p")[0])
    if len(data) > MAX_BYTES:
        raise AttachmentError(f"{name}: larger than 10 MB")
    if not data:
        raise AttachmentError(f"{name}: the file is empty")
    suffix = _suffix(name)
    att_id = f"A-{secrets.token_hex(8)}"
    if suffix in IMAGE_SUFFIXES:
        try:  # a crafted image must not exhaust or crash the server: decode in a child process
            body, mime, ext = run_limited(_image, name, data)
        except SandboxError:
            raise AttachmentError(f"{name}: could not read this image") from None
        (folder / f"{att_id}{ext}").write_bytes(body)
        a = Attachment(
            att_id, None, "image", name, mime, len(body), f"{att_id}{ext}", 0, 0, 0, False,
            now.isoformat(),
        )  # fmt: skip
        db.add_attachment(a)
        return a
    if suffix not in DOCUMENT_SUFFIXES:
        raise AttachmentError(f"{name}: unsupported file type")
    path = folder / f"{att_id}{suffix}"
    path.write_bytes(data)
    try:
        text = _document(path)
        pages = 0
        if not text.strip() and suffix == ".pdf":
            try:
                pages = run_limited(_render_pages, path, folder, att_id)
            except SandboxError as e:
                raise AttachmentError(f"{name}: {e}") from None
        statement = is_statement(path)
    except BaseException:
        _remove(folder, att_id)
        raise
    (folder / f"{att_id}.txt").write_text(text, encoding="utf-8")
    a = Attachment(
        att_id, None, "document", name, MIME.get(suffix, "application/octet-stream"), len(data),
        path.name, len(text), math.ceil(len(text) / PART_CHARS), pages, statement,
        now.isoformat(),
    )  # fmt: skip
    db.add_attachment(a)
    return a
