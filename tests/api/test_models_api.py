from datetime import datetime

import pytest

from server.agent.adapters import FakeAdapter
from server.agent.core import Reply
from server.agent.routing import RoutingStatus
from server.config import ModelChoice, ModelConfig
from server.integrations.openrouter_catalog import Catalog
from server.store.db import Db
from tests.openrouter_fixtures import recorded

TERRA, KIMI, GLM, SONNET = (
    "openai/gpt-6.1-terra",
    "moonshotai/kimi-k3.1-pro",
    "z-ai/glm-5.3",
    "anthropic/claude-sonnet-5.5",
)
SAY = [{"text": "ok"}]


@pytest.fixture
def cfg(ctx):
    chat = ModelConfig(provider="openrouter", model=TERRA, choices=[KIMI, GLM, SONNET])
    return ctx.config.model_copy(update={"models": {"chat": chat}})


@pytest.fixture
def catalog(tmp_path):
    cat = Catalog(tmp_path / "model_catalog.json", fetch=recorded)
    cat.refresh([TERRA, KIMI, GLM, SONNET])
    return cat


@pytest.fixture
def client(make_client, catalog):
    return make_client([Reply(text="ok")] * 6, catalog=catalog)


def send(client, **body):
    return client.post("/api/chat", json={"text": "hi", **body})


def conversation(client):
    [row] = client.get("/api/conversations").json()
    return client.get(f"/api/conversations/{row['id']}").json()


def test_choice_saved_with_turn(client):
    r = send(client, model=KIMI, effort="low")
    assert r.status_code == 200
    got = conversation(client)
    assert (got["model"], got["effort"]) == (KIMI, "low")
    send(client, conversation_id=got["id"], effort="none")  # effort alone keeps the model
    got = conversation(client)
    assert (got["model"], got["effort"]) == (KIMI, "none")
    send(client, conversation_id=got["id"], model=GLM)  # glm has no "none": back to its default
    got = conversation(client)
    assert (got["model"], got["effort"]) == (GLM, None)


def test_model_switch_resets_effort(client):
    send(client, model=TERRA, effort="high")
    cid = conversation(client)["id"]
    send(client, conversation_id=cid, model=KIMI)  # kimi lists high too: still its own default
    got = conversation(client)
    assert (got["model"], got["effort"]) == (KIMI, None)
    send(client, conversation_id=cid, effort="low")
    send(client, conversation_id=cid, model=KIMI)  # the same model again keeps the level
    got = conversation(client)
    assert (got["model"], got["effort"]) == (KIMI, "low")


def test_unknown_model_422(client, db):
    r = send(client, model="example/not-offered")
    assert r.status_code == 422 and r.json()["detail"] == "That model is not offered."
    assert db.list_conversations() == []  # nothing was saved


def test_effort_not_listed_422(client, db):
    r = send(client, model=GLM, effort="none")
    assert r.status_code == 422
    assert r.json()["detail"] == "That model does not take this thinking level."
    assert send(client, effort="max").status_code == 200  # the default model lists max
    assert len(db.list_conversations()) == 1


def test_stale_choice_uses_default(client, db, cfg):
    cid = db.new_conversation(datetime.now())
    db.conn.execute(
        "update conversations set model=?, effort='high' where id=?", ("example/retired", cid)
    )
    db.conn.commit()
    got = client.get(f"/api/conversations/{cid}").json()
    assert (got["model"], got["effort"]) == (None, "high")  # terra lists high
    db.conn.execute("update conversations set model=?, effort='none' where id=?", (GLM, cid))
    db.conn.commit()
    got = client.get(f"/api/conversations/{cid}").json()
    assert (got["model"], got["effort"]) == (GLM, None)  # glm cannot turn thinking off
    assert send(client, conversation_id=cid).status_code == 200


def test_local_mode_ignores_choice(cfg, make_client, catalog):
    cfg._routing = RoutingStatus("local_first", None, [])
    client = make_client([], catalog=catalog)
    listing = client.get("/api/models").json()
    assert listing["enabled"] is False and [m["id"] for m in listing["models"]] == [TERRA]
    client = make_client([Reply(text="ok")], catalog=catalog)
    assert send(client, model="example/not-offered", effort="max").status_code == 200
    got = conversation(client)
    assert (got["model"], got["effort"]) == (None, None)
    db = Db(cfg.db_path, cfg.user_id)
    db.conn.execute("update conversations set model=?, effort='high' where id=?", (KIMI, got["id"]))
    db.conn.commit()  # a choice stored while the picker was on reads as none, as the turn uses it
    assert (conversation(client)["model"], conversation(client)["effort"]) == (None, None)


def test_turn_uses_the_effective_choice(make_client, catalog, db):
    asked: list[dict] = []

    def factory(**kw):
        asked.append(kw)
        return FakeAdapter([Reply(text="ok")])

    client = make_client(factory=factory, catalog=catalog)
    assert send(client).status_code == 200
    assert asked == [{}]  # no choice: the factory's own default
    [cid] = [c.id for c in db.list_conversations()]
    assert send(client, conversation_id=cid, model=KIMI, effort="none").status_code == 200
    assert asked[-1] == {"choice": ModelChoice(KIMI, "none")}
    db.conn.execute("update conversations set model=? where id=?", ("example/retired", cid))
    db.conn.commit()
    assert send(client, conversation_id=cid).status_code == 200
    assert asked[-1] == {"choice": ModelChoice(None, "none")}  # default model; terra takes none


def test_refresh_task_runs_when_stale(cfg, make_client, tmp_path, caplog):
    import threading

    calls: list[list[str]] = []
    called = threading.Event()

    class Counting(Catalog):
        def refresh(self, model_ids):
            calls.append(model_ids)
            called.set()
            raise OSError("disk full")  # a failed write must not end the task or the app

    stale = Counting(tmp_path / "stale.json", fetch=recorded)
    with make_client(login=False, start_scheduler=True, catalog=stale):
        assert called.wait(5)
    assert calls == [[TERRA, KIMI, GLM, SONNET]]
    assert "catalogue refresh failed" in caplog.text


def test_failed_refresh_retries_within_the_hour(tmp_path):
    import asyncio

    from server.api.app import REFRESH_EVERY, RETRY_AFTER, _refresh_catalog

    outcomes = [None, OSError("disk full"), recorded]  # nothing fetched, a raise, then success
    waits: list[float] = []

    class Scripted(Catalog):
        def refresh(self, model_ids):
            self.fetch = outcomes.pop(0)
            if isinstance(self.fetch, Exception):
                raise self.fetch
            if self.fetch is not None:
                super().refresh(model_ids)

    class Done(Exception):
        pass

    async def sleep(seconds):
        waits.append(seconds)
        if len(waits) == 4:
            raise Done

    cat = Scripted(tmp_path / "c.json", fetch=recorded)
    with pytest.raises(Done):
        asyncio.run(_refresh_catalog(cat, [TERRA], sleep=sleep))
    assert waits == [RETRY_AFTER, RETRY_AFTER, REFRESH_EVERY, REFRESH_EVERY]
    assert RETRY_AFTER == 3600 and cat.capabilities(TERRA) is not None


def test_dropped_choice_is_logged_once(cfg, catalog, caplog, monkeypatch):
    from server.api import models

    monkeypatch.setattr(models, "_LOGGED", set())
    catalog.models[SONNET]["supported_parameters"] = ["max_tokens"]
    with caplog.at_level("INFO"):
        for _ in range(3):  # the turn and the view read it each time
            models.offered_models(cfg, catalog)
    assert caplog.text.count("anthropic/claude-sonnet-5.5 not offered") == 1

def test_models_list_off_only_when_allowed(client):
    listing = client.get("/api/models").json()
    assert listing["enabled"] is True
    assert listing["default"] == {"model": TERRA, "effort": None}
    assert [m["id"] for m in listing["models"]] == [TERRA, KIMI, GLM, SONNET]
    off = {m["id"]: m["can_turn_off"] for m in listing["models"]}
    assert off == {TERRA: True, KIMI: True, GLM: False, SONNET: False}
    glm = listing["models"][2]
    assert glm == {
        "id": GLM, "name": glm["name"], "vision": False, "efforts": ["max", "high", "low"],
        "default_effort": "max", "can_turn_off": False,
    }  # fmt: skip


def test_unknown_default_is_still_listed(make_client, cfg, tmp_path):
    empty = Catalog(tmp_path / "none.json", fetch=recorded)
    listing = make_client([], catalog=empty).get("/api/models").json()
    [default] = listing["models"]
    assert default["id"] == TERRA and default["efforts"] == [] and not default["vision"]
    assert default["can_turn_off"] is False


def test_too_long_text_message(client):
    r = send(client, text="x" * 9000)
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == (
        "Value error, That message is too long (8,000 characters at most). "
        "Attach it as a file instead."
    )


def test_choice_without_tools_or_zdr_is_not_offered(cfg, make_client, catalog, caplog, monkeypatch):
    monkeypatch.setattr("server.api.models._LOGGED", set())
    catalog.zdr[GLM] = []  # no ZDR endpoint at all
    catalog.models[SONNET]["supported_parameters"] = ["max_tokens"]  # cannot call tools
    zdr_cfg = cfg.model_copy(
        update={"models": {"chat": cfg.models["chat"].model_copy(update={"zdr": True})}}
    )
    zdr_cfg._routing = cfg._routing
    from server.api.models import offered_models

    with caplog.at_level("INFO"):
        assert [c.id for c in offered_models(zdr_cfg, catalog)] == [TERRA, KIMI]
    assert "z-ai/glm-5.3" in caplog.text and "anthropic/claude-sonnet-5.5" in caplog.text
    assert [c.id for c in offered_models(cfg, catalog)] == [TERRA, KIMI, GLM]  # tools only


def test_model_id_over_200_characters_422(client):
    r = send(client, model="m" * 201)
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert isinstance(detail, list) and detail[0]["loc"][-1] == "model"  # the schema, not a lookup
