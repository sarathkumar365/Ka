import io
from datetime import date, datetime
from decimal import Decimal

import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from server.attachments.ingest import AttachmentError, save_upload
from server.store.db import Db
from tests.fixtures.statement_pdf import SpecRow, StatementSpec, build_statement

NOW = datetime(2031, 4, 5, 12, 0)


@pytest.fixture
def cfg(ctx):
    return ctx.config


@pytest.fixture
def db(cfg):
    return Db(cfg.db_path, cfg.user_id)


def jpeg_with_gps(w: int, h: int) -> bytes:
    img = Image.new("RGB", (w, h), "red")
    exif = Image.Exif()
    exif[0x8825] = {2: (1.0, 2.0, 3.0)}  # GPSInfo: latitude
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    return out.getvalue()



def pdf_with_chars(n: int) -> bytes:
    out = io.BytesIO()
    c = canvas.Canvas(out)
    line, written, y = "lorem ipsum dolor sit amet " * 3, 0, 800
    while written < n:
        c.drawString(20, y, line)
        written += len(line)
        y -= 12
        if y < 40:
            c.showPage()
            y = 800
    c.save()
    return out.getvalue()


def pdf_image_only(pages: int) -> bytes:
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=(612, 792))
    for _ in range(pages):
        c.rect(50, 50, 200, 200)
        c.showPage()
    c.save()
    return out.getvalue()


def test_image_resized_and_exif_dropped(cfg, db):
    a = save_upload(cfg, db, "p.jpg", jpeg_with_gps(4000, 3000), NOW)
    img = Image.open(cfg.attachments_dir / a.path)
    assert max(img.size) == 2048 and not img.getexif()
    assert a.kind == "image" and db.get_attachment(a.id) == a


def test_unknown_image_refused_and_nothing_left(cfg, db):
    ico = io.BytesIO()
    Image.new("RGB", (16, 16)).save(ico, "ICO")  # a real picture, but not a format Ka takes
    with pytest.raises(AttachmentError, match="unsupported image type"):
        save_upload(cfg, db, "x.png", ico.getvalue(), NOW)
    with pytest.raises(AttachmentError, match="unsupported image type"):
        save_upload(cfg, db, "fake.jpg", b"not an image at all", NOW)
    assert not any(cfg.attachments_dir.glob("*"))


def test_pdf_text_extracted_in_parts(cfg, db):
    a = save_upload(cfg, db, "r.pdf", pdf_with_chars(20_000), NOW)
    assert a.kind == "document" and a.chars >= 20_000 and a.parts == 3
    assert not a.statement


def test_csv_becomes_table_summary(cfg, db):
    rows = "".join(f"r{i},{i}\n" for i in range(1, 121)).encode()
    a = save_upload(cfg, db, "t.csv", b"name,amount\n" + rows, NOW)
    text = (cfg.attachments_dir / f"{a.id}.txt").read_text()
    assert "columns: name, amount" in text and "rows: 120" in text
    assert "r120\t120" in text  # every row is readable by files_read and files_search


def test_scanned_pdf_pages_rendered(cfg, db):
    a = save_upload(cfg, db, "s.pdf", pdf_image_only(pages=6), NOW)
    assert a.chars == 0 and a.page_images == 4
    assert (cfg.attachments_dir / f"{a.id}-p4.jpg").exists()


def test_statement_accepted_and_flagged(cfg, db, tmp_path):
    path = tmp_path / "st.pdf"
    rows = [SpecRow(date(2031, 3, 25), "Point of sale purchase", "Apos Cafe", Decimal("-4.50"))]
    build_statement(path, StatementSpec(rows=rows))
    a = save_upload(cfg, db, "st.pdf", path.read_bytes(), NOW)
    assert a.statement and a.chars > 0


def test_corrupt_png_is_refused_not_a_crash(cfg, db):
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "red").save(buf, "PNG")
    data = bytearray(buf.getvalue())
    idat = data.index(b"IDAT")
    data[idat + 6] ^= 0xFF  # damage the compressed pixels, so the chunk checksum no longer matches
    with pytest.raises(AttachmentError, match="unsupported image type"):
        save_upload(cfg, db, "bad.png", bytes(data), NOW)
    assert not any(cfg.attachments_dir.glob("*")) if cfg.attachments_dir.exists() else True


@pytest.mark.parametrize(
    ("fmt", "suffix"),
    [("MPO", "jpg"), ("GIF", "gif"), ("BMP", "bmp"), ("TIFF", "tiff"), ("AVIF", "avif"), ("HEIF", "heic")],
)
def test_phone_and_common_formats_are_accepted(cfg, db, fmt, suffix):
    import pillow_heif

    pillow_heif.register_heif_opener()
    img = Image.new("RGB", (40, 30), "red")
    buf = io.BytesIO()
    img.save(buf, fmt, **({"save_all": True, "append_images": [img]} if fmt == "MPO" else {}))
    a = save_upload(cfg, db, f"photo.{suffix}", buf.getvalue(), NOW)
    assert a.kind == "image" and a.mime in ("image/jpeg", "image/png")
    assert Image.open(cfg.attachments_dir / a.path).size == (40, 30)


def test_image_decode_runs_in_the_sandbox(cfg, db, monkeypatch):
    from server.attachments import ingest

    seen = []
    monkeypatch.setattr(ingest, "run_limited", lambda fn, *a, **k: seen.append(fn) or fn(*a))
    save_upload(cfg, db, "x.jpg", jpeg_with_gps(20, 20), NOW)
    assert ingest._image in seen
