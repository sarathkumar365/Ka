"""Turn an uploaded document into plain text. No model involved."""

import logging
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

import pdfplumber
from docx import Document
from striprtf.striprtf import rtf_to_text

from server.finance.parser import StatementFormatError

SUPPORTED = {
    ".pdf": "PDF",
    ".docx": "Word",
    ".odt": "OpenDocument",
    ".rtf": "Rich text",
    ".html": "HTML",
    ".htm": "HTML",
    ".txt": "Text",
    ".md": "Markdown",
}

log = logging.getLogger(__name__)


class IntakeError(Exception):
    """Message is safe to show the owner."""


class IsStatement(IntakeError):
    """The upload is a bank statement the importer understands; intake skips it."""


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


MAX_PAGES = 60
MAX_TEXT = 2_000_000  # characters kept from one document; far more than any resume


def _pdf(path: Path) -> str:
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise IntakeError(f"{path.name}: more than {MAX_PAGES} pages")
        parts, size = [], 0
        for page in pdf.pages:
            text = page.extract_text() or ""
            parts.append(text)
            size += len(text)
            if size > MAX_TEXT:
                break
        return "\n".join(parts)


MAX_UNZIPPED = 50 * 1024 * 1024


def _zip_guard(path: Path) -> None:
    """DOCX and ODT are zips; refuse one that expands far beyond a document's size. The sizes in
    the zip's own headers can lie, so every member is inflated and counted, up to the limit."""
    left = MAX_UNZIPPED
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            with z.open(info) as member:
                while chunk := member.read(1024 * 1024):
                    left -= len(chunk)
                    if left < 0:
                        raise IntakeError(f"{path.name}: too large when unpacked")


def _docx(path: Path) -> str:
    _zip_guard(path)
    doc = Document(str(path))
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def _odt(path: Path) -> str:
    _zip_guard(path)
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read("content.xml"))
    paragraphs = []
    for el in root.iter():
        if el.tag.endswith("}p") or el.tag.endswith("}h"):
            paragraphs.append("".join(el.itertext()))
    return "\n".join(paragraphs)


def _html(path: Path) -> str:
    parser = _Text()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    return "".join(parser.parts)


def _plain(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _rtf(path: Path) -> str:
    return rtf_to_text(_plain(path))


READERS = {
    ".pdf": _pdf,
    ".docx": _docx,
    ".odt": _odt,
    ".rtf": _rtf,
    ".html": _html,
    ".htm": _html,
    ".txt": _plain,
    ".md": _plain,
}


def _read(path: Path, skip_statements: bool = False) -> str:
    if skip_statements and path.suffix.lower() == ".pdf":
        from server.finance.parser import _parse_file

        try:  # in this same child, so one file costs one process and one deadline
            _parse_file(path)
        except StatementFormatError:
            pass
        else:
            raise IsStatement(f"{path.name} is a bank statement; use the statement import")
    try:
        return READERS[path.suffix.lower()](path)[:MAX_TEXT]
    except IntakeError:
        raise
    except Exception:  # parsers raise many types for broken files
        log.warning("could not read %s", path.suffix, exc_info=True)
        raise IntakeError(f"{path.name}: could not be read") from None


def _is_statement(path: Path) -> bool:
    from server.finance.parser import _parse_file

    try:
        _parse_file(path)
    except Exception:  # noqa: BLE001  not a statement, or a broken PDF: either way not one
        return False
    return True


def is_statement(path: Path) -> bool:
    """The finance parser recognises this PDF as a bank statement (in the sandbox)."""
    from server.sandbox import SandboxError, run_limited

    if path.suffix.lower() != ".pdf":
        return False
    try:
        return run_limited(_is_statement, path)
    except SandboxError:
        return False


def read_document(path: Path, skip_statements: bool = False, allow_empty: bool = False) -> str:
    """Read in a child process with a time and memory cap: uploads come from anyone.
    skip_statements: a statement PDF raises IsStatement instead of being read.
    allow_empty: a file with no text (a scanned PDF) returns "" instead of raising."""
    from server.sandbox import SandboxError, run_limited

    if path.suffix.lower() not in READERS:
        raise IntakeError(
            f"{path.name}: unsupported file type (use {', '.join(sorted(SUPPORTED))})"
        )
    try:
        text = run_limited(_read, path, skip_statements)
    except SandboxError as e:
        raise IntakeError(f"{path.name}: {e}") from None
    if not text.strip():
        if allow_empty:
            return ""
        raise IntakeError(f"no readable text in {path.name}")
    return text

