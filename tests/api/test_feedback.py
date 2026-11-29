import httpx
import pytest
from fastapi.testclient import TestClient

from server.agent.adapters.fake import FakeAdapter
from server.api import feedback as feedback_api
from server.api.app import create_app
from server.tracing import send_score
from tests.api.conftest import NOW
from tests.conftest import add_account

ENV = {"LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk"}


@pytest.fixture
def cfg(ctx):  # overrides tests/api/conftest.py: make_client builds from this flagged copy
    return ctx.config.model_copy(update={"flags": {"feedback": True}})


@pytest.fixture
def reply(db):
    conv = db.new_conversation(NOW)
    return db.add_message(conv, {"role": "assistant", "content": "Hi"}, NOW, "a" * 32), conv


def test_feedback_upserts_one_row(make_client, db, reply):
    mid, conv = reply
    c = make_client()
    for body in (
        {"rating": "up"},
        {"rating": "down"},
        {"rating": "down", "note": "wrong total"},
    ):
        assert c.post("/api/feedback", json={"message_id": mid, **body}).json() == {"saved": True}
    rows = db.conn.execute("select rating, note from feedback").fetchall()
    assert rows == [("down", "wrong total")]
    item = c.get(f"/api/conversations/{conv}").json()["items"][0]
    assert item["id"] == mid and item["feedback"] == {"rating": "down", "note": "wrong total"}


def test_feedback_saved_when_langfuse_down(make_client, db, reply, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("down")

    def sender(trace_id, rating, note):
        client = httpx.Client(transport=httpx.MockTransport(refuse))
        assert send_score(trace_id, rating, note, env=ENV, client=client) is False

    monkeypatch.setattr(feedback_api, "send_score", sender)
    r = make_client().post("/api/feedback", json={"message_id": reply[0], "rating": "up"})
    assert r.status_code == 200
    assert db.conn.execute("select count(*) from feedback").fetchone()[0] == 1


def test_score_body_matches_langfuse_api():
    seen = {}

    def ok(request):
        seen["url"], seen["body"] = str(request.url), request.read()
        return httpx.Response(200, json={})

    client = httpx.Client(transport=httpx.MockTransport(ok))
    assert send_score("t" * 32, "down", "bad", env=ENV, client=client)
    assert seen["url"] == "http://localhost:3000/api/public/scores"
    assert b'"id":"' + b"t" * 32 + b'-user-feedback"' in seen["body"].replace(b" ", b"")
    assert b'"value":0' in seen["body"].replace(b" ", b"")


def test_feedback_other_users_message_404(make_client, cfg, reply):
    c = make_client(login=False)
    c.cookies.set("ka_session", add_account(cfg, "other"))
    r = c.post("/api/feedback", json={"message_id": reply[0], "rating": "up"})
    assert r.status_code == 404


def test_route_is_hidden_while_flag_off(cfg, reply):
    off = cfg.model_copy(update={"flags": {}})
    c = TestClient(create_app(off, lambda: FakeAdapter([])), base_url="http://localhost")
    c.cookies.set("ka_session", add_account(off))
    assert c.post("/api/feedback", json={"message_id": reply[0], "rating": "up"}).status_code == 404


def test_taps_send_one_score_id_with_current_rating(make_client, reply, monkeypatch):
    sent = []
    monkeypatch.setattr(feedback_api, "send_score", lambda *a: sent.append(a))
    c = make_client()
    for body in ({"rating": "up"}, {"rating": "down"}, {"rating": "down", "note": "off"}):
        c.post("/api/feedback", json={"message_id": reply[0], **body})
    assert {s[0] for s in sent} == {"a" * 32} and len(sent) == 3
    assert [s[1] for s in sent] == ["up", "down", "down"] and sent[-1][2] == "off"


def test_private_chat_note_stays_out_of_langfuse(make_client, db, reply, monkeypatch):
    sent = []
    monkeypatch.setattr(feedback_api, "send_score", lambda *a: sent.append(a))
    db.mark_private(reply[1])
    c = make_client()
    c.post("/api/feedback", json={"message_id": reply[0], "rating": "down", "note": "Rent 1500"})
    assert sent == [("a" * 32, "down", None)]
    assert db.conn.execute("select note from feedback").fetchone() == ("Rent 1500",)
