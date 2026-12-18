"""The model copy of a conversation with its attachments filled in. Stored messages only carry
references ({id, kind, name}); here they become text and image parts for one model call."""

import base64

from server.agent.context import wrap_untrusted
from server.config import Config
from server.integrations.openrouter_catalog import Catalog
from server.store.db import Attachment, Db

INLINE_CHARS = 12_000  # a document this short goes in whole
INLINE_BUDGET = 40_000  # all whole documents of one model call together, newest first
PREVIEW_CHARS = 1_500  # start of a longer document, next to its outline
MAX_IMAGES_IN_VIEW = 4  # images resent on every call; older ones become a line of text
NO_VISION = "[image {name} attached; the current model cannot see images]"
OLD_IMAGE = "[image {name} from an earlier turn, no longer shown]"
SCANNED = "file {name} has no text layer (scanned?) and the current model cannot see images"
MISSING = "[file {name} is no longer available]"


def clean_name(name: str) -> str:
    """A file name safe to show the model: no markup characters, quotes or line breaks."""
    kept = "".join(" " if ch.isspace() or not ch.isprintable() else ch for ch in name)
    kept = "".join(ch for ch in kept if ch not in '<>"`')
    return " ".join(kept.split())[:200] or "file"


def has_attachments(messages: list[dict]) -> bool:
    return any(m.get("attachments") for m in messages)


def sees_images(model: str, catalog: Catalog | None) -> bool:
    """Only when the catalogue says the model the turn asks first takes images. A local model,
    a direct OpenAI one or any id the catalogue lacks gets the "cannot see images" line."""
    caps = catalog.capabilities(model) if catalog is not None else None
    return bool(caps and caps.vision)


def _text(text: str) -> dict:
    return {"type": "text", "text": text}


def _image_part(cfg: Config, path: str, mime: str, cache: dict[str, dict]) -> dict | None:
    """Read and encoded once per turn: every model call of a turn resends the same images."""
    if path in cache:
        return cache[path]
    try:
        data = (cfg.attachments_dir / path).read_bytes()
    except OSError:
        return None
    url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
    cache[path] = {"type": "image_url", "image_url": {"url": url}}
    return cache[path]


def _document(
    cfg: Config, a: Attachment, shown: set[str], whole: set[str], vision: bool,
    cache: dict[str, dict],
) -> list[dict]:  # fmt: skip
    head = f"file {clean_name(a.name)} (id {a.id})"
    if a.chars == 0:
        if a.page_images and vision:
            pages = [
                _image_part(cfg, f"{a.id}-p{n}.jpg", "image/jpeg", cache)
                for n in range(1, a.page_images + 1)
                if f"{a.id}-p{n}" in shown
            ]
            pages = [p for p in pages if p is not None]
            if pages:
                return [_text(f"{head}: scanned, pages 1 to {len(pages)} as images"), *pages]
        return [_text(SCANNED.format(name=clean_name(a.name)))]
    try:
        text = (cfg.attachments_dir / f"{a.id}.txt").read_text(encoding="utf-8")
    except OSError:
        return [_text(MISSING.format(name=clean_name(a.name)))]
    source = f"file:{clean_name(a.name)}"
    if a.id in whole:
        return [_text(f"{head}:\n{wrap_untrusted(source, text)}")]
    outline = (
        f"{head}: {a.chars} characters in {a.parts} parts; read with files_read or "
        f"files_search. Start:\n{wrap_untrusted(source, text[:PREVIEW_CHARS])}"
    )
    return [_text(outline)]


def _images_in_view(rows: dict[str, Attachment], messages: list[dict]) -> set[str]:
    """Keys of the last MAX_IMAGES_IN_VIEW images in message order: photo ids and scanned pages."""
    keys: list[str] = []
    for m in messages:
        for ref in m.get("attachments") or []:
            a = rows.get(ref["id"])
            if a is None:
                continue
            if a.kind == "image":
                keys.append(a.id)
            elif a.chars == 0:
                keys += [f"{a.id}-p{n}" for n in range(1, a.page_images + 1)]
    return set(keys[-MAX_IMAGES_IN_VIEW:])


def _whole_documents(rows: dict[str, Attachment], messages: list[dict]) -> set[str]:
    """Ids of documents that go in whole: short ones, newest first, while INLINE_BUDGET lasts.
    Older or longer ones go as an outline the model reads with files_read."""
    whole: set[str] = set()
    left = INLINE_BUDGET
    for m in reversed(messages):
        for ref in reversed(m.get("attachments") or []):
            a = rows.get(ref["id"])
            if a is None or a.kind != "document" or a.id in whole or not a.chars:
                continue
            if a.chars <= INLINE_CHARS and a.chars <= left:
                whole.add(a.id)
                left -= a.chars
    return whole


def expand(
    messages: list[dict],
    db: Db,
    cfg: Config,
    model: str,
    catalog: Catalog | None,
    cache: dict[str, dict] | None = None,
) -> list[dict]:
    """A new list: messages with attachments get multi-part content and lose the key, which
    providers would refuse. Others are passed through as they are. Images go only to a `model`
    the catalogue says takes them. `cache` holds image parts across the model calls of one turn."""
    cache = {} if cache is None else cache
    if not has_attachments(messages):
        return messages
    rows = {
        r["id"]: a
        for m in messages
        for r in m.get("attachments") or []
        if (a := db.get_attachment(r["id"])) is not None
    }
    shown = _images_in_view(rows, messages)
    whole = _whole_documents(rows, messages)
    vision = sees_images(model, catalog)
    out = []
    for m in messages:
        refs = m.get("attachments")
        if not refs:
            out.append(m)
            continue
        parts = [_text(m.get("content") or "")]
        for ref in refs:
            a = rows.get(ref["id"])
            if a is None:
                parts.append(_text(MISSING.format(name=clean_name(ref.get("name", "file")))))
            elif a.kind == "document":
                parts += _document(cfg, a, shown, whole, vision, cache)
            elif not vision:
                parts.append(_text(NO_VISION.format(name=clean_name(a.name))))
            elif a.id not in shown:
                parts.append(_text(OLD_IMAGE.format(name=clean_name(a.name))))
            else:
                part = _image_part(cfg, a.path, a.mime, cache)
                parts.append(part or _text(MISSING.format(name=clean_name(a.name))))
        out.append({k: v for k, v in m.items() if k != "attachments"} | {"content": parts})
    return out
