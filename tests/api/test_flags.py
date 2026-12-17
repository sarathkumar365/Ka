from pathlib import Path

import pytest

from server.config import Config, ConfigError, load_config
from server.flags import FLAGS, is_on


def test_unknown_flag_in_config_is_rejected(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("data_repo: /x\nflags: {web_serch: true}\n")
    with pytest.raises(ConfigError, match="web_serch"):
        load_config(path)


def test_is_on_defaults_off_and_rejects_typos():
    cfg = Config(data_repo=Path("/x"))
    assert is_on(cfg, "movies") is False
    with pytest.raises(KeyError):
        is_on(cfg, "lops")


def test_settings_lists_every_known_flag(make_client):
    flags = make_client().get("/api/settings").json()["flag_info"]
    assert {f["name"] for f in flags} == set(FLAGS)
    assert all({"name", "description", "on"} <= f.keys() for f in flags)


def test_stable_features_need_no_flag(make_client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    c = make_client()  # the test config sets no flags at all
    s = c.get("/api/settings").json()
    assert set(s["flags"]) == {
        "google", "tracing", "web_search", "movies", "local_models", "open_signup"
    }  # fmt: skip
    assert s["voice_ready"] is False
    assert c.get("/api/loops").status_code == 200
    r = c.post("/api/feedback", json={"message_id": 999999, "rating": "up"})
    assert r.status_code == 404 and r.json()["detail"] == "no such message"
