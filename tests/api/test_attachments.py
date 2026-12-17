import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server.agent.adapters.fake import FakeAdapter
from server.api.app import create_app
from tests.conftest import add_account


@pytest.fixture
def cfg(ctx):  # overrides tests/api/conftest.py: make_client builds from this flagged copy
    return ctx.config.model_copy(update={"flags": {"attachments": True}})


def png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 30), "blue").save(out, "PNG")
    return out.getvalue()


def upload(client, name="p.png", data=None):
    return client.post("/api/attachments", files={"file": (name, data or png(), "image/png")})


def test_routes_hidden_while_flag_off(cfg):
    off = cfg.model_copy(update={"flags": {}})
    c = TestClient(create_app(off, lambda: FakeAdapter([])), base_url="http://localhost")
    c.cookies.set("ka_session", add_account(off))
    assert upload(c).status_code == 404
    assert c.get("/api/attachments/A-1/content").status_code == 404


def test_upload_then_content_only_for_owner(make_client, cfg):
    a = make_client()
    r = upload(a)
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "image" and body["name"] == "p.png" and body["id"].startswith("A-")
    got = a.get(f"/api/attachments/{body['id']}/content")
    assert got.status_code == 200 and got.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(got.content)).size == (40, 30)
    b = make_client(login=False)
    b.cookies.set("ka_session", add_account(cfg, "u_b"))
    assert b.get(f"/api/attachments/{body['id']}/content").status_code == 404


def test_bad_upload_is_400_with_reason(make_client):
    c = make_client()
    r = upload(c, "x.gif", b"GIF89a not really")
    assert r.status_code == 400 and "unsupported image type" in r.json()["detail"]
    r = upload(c, "big.pdf", b"x" * (10 * 1024 * 1024 + 1))
    assert r.status_code == 400 and r.json()["detail"] == "big.pdf: larger than 10 MB"
