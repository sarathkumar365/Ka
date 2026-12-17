import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server.agent.adapters import AdapterError
from server.agent.adapters.base import Reply
from server.agent.adapters.fake import FakeAdapter
from server.api.app import create_app
from tests.api.test_chat import frames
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


def test_uploaded_html_downloads_instead_of_rendering(make_client):
    c = make_client()
    att = upload(c, "invoice.html", b"<html><body><form>sign in</form></body></html>").json()["id"]
    got = c.get(f"/api/attachments/{att}/content")
    assert got.status_code == 200 and got.headers["content-disposition"].startswith("attachment")


def test_bad_upload_is_400_with_reason(make_client):
    c = make_client()
    r = upload(c, "x.gif", b"GIF89a not really")
    assert r.status_code == 400 and "unsupported image type" in r.json()["detail"]
    r = upload(c, "big.pdf", b"x" * (10 * 1024 * 1024 + 1))
    assert r.status_code == 400 and r.json()["detail"] == "big.pdf: larger than 10 MB"


def test_picked_image_preview_allowed_and_huge_upload_refused_early(make_client):
    c = make_client()
    csp = c.get("/api/auth/status").headers["content-security-policy"]
    assert "img-src 'self' data: blob:" in csp  # local previews of picked photos
    r = c.post(
        "/api/attachments", content=b"x", headers={"content-length": str(20 * 1024 * 1024)}
    )
    assert r.status_code == 413


def test_chat_with_foreign_attachment_is_404(make_client, cfg, db):
    b = make_client(login=False)
    b.cookies.set("ka_session", add_account(cfg, "u_b"))
    foreign = upload(b).json()["id"]
    a = make_client([Reply(text="ok")])
    r = a.post("/api/chat", json={"text": "hi", "attachments": [foreign]})
    assert r.status_code == 404
    assert db.list_conversations() == []


def test_empty_message_needs_an_attachment(make_client):
    assert make_client().post("/api/chat", json={"text": "  "}).status_code == 422


def test_attachment_only_message_is_stored_and_listed(make_client, db):
    c = make_client([Reply(text="ok")])
    att = upload(c).json()["id"]
    events = frames(c, {"text": "", "attachments": [att]})
    cid = next(d["id"] for e, d in events if e == "conversation")
    items = c.get(f"/api/conversations/{cid}").json()["items"]
    assert items[0] == {
        "kind": "user", "text": "", "attachments": [{"id": att, "kind": "image", "name": "p.png"}]
    }
    assert db.get_attachment(att).conversation_id == cid


class _Down:
    def complete(self, messages, tools):
        raise AdapterError("down")


def test_failed_reply_keeps_message_and_files(make_client):
    """The turn claim saves the message before the model runs; a repeated client_id is refused."""
    c = make_client(factory=lambda: _Down())
    att = upload(c).json()["id"]
    ev = frames(c, {"text": "what is this", "attachments": [att], "client_id": "c-0001abcd"})
    assert ("error", {"message": "down"}) in ev
    cid = next(d["id"] for e, d in ev if e == "conversation")
    items = c.get(f"/api/conversations/{cid}").json()["items"]
    assert items[0]["text"] == "what is this" and items[0]["attachments"][0]["id"] == att
    r = c.post("/api/chat", json={"text": "x", "client_id": "c-0001abcd"})
    assert (r.status_code, r.json()["detail"]) == (409, "This message was already sent.")
