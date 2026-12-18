from pathlib import Path

import pytest

from server.config import ConfigError, load_config


def test_loads_paths_flags_and_expands_home(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("data_repo: ~/x\nflags:\n  movies: false\n")
    cfg = load_config(f)
    assert cfg.data_repo == Path.home() / "x"
    assert cfg.flags["movies"] is False
    assert cfg.finance_dir == Path.home() / "x" / "local" / "finance"


def test_missing_file_and_unknown_key_raise(tmp_path):
    with pytest.raises(ConfigError, match="config.example.yaml"):
        load_config(tmp_path / "nope.yaml")
    f = tmp_path / "c.yaml"
    f.write_text("data_repo: /x\nbogus: 1\n")
    with pytest.raises(ConfigError):
        load_config(f)
    f.write_text("data_repo: [\n")
    with pytest.raises(ConfigError, match="c.yaml"):
        load_config(f)


def test_models_parse_and_unknown_provider_is_rejected(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text(
        "data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: m1}\n"
        "  local: {provider: ollama, model: g, base_url: 'http://localhost:11434/v1'}\n"
    )
    cfg = load_config(f)
    assert cfg.models["chat"].model == "m1"
    assert cfg.models["local"].base_url == "http://localhost:11434/v1"
    assert cfg.db_path == Path("/x/local/ka.db")
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: bogus, model: m}\n")
    with pytest.raises(ConfigError):
        load_config(f)
    # KA-034: OpenAI refuses tools with any effort but none, so only off loads
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openai, model: m, reasoning: off}\n")
    assert load_config(f).models["chat"].reasoning == "none"
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openai, model: m, reasoning: low}\n")
    with pytest.raises(ConfigError, match="reasoning: off only"):
        load_config(f)


def test_per_account_values_never_come_from_config(tmp_path):
    import pytest

    from server.config import ConfigError, load_config

    path = tmp_path / "config.yaml"
    path.write_text(f"data_repo: {tmp_path}\nuser_id: avery\n")
    with pytest.raises(ConfigError, match="not allowed in config.yaml: user_id"):
        load_config(path)
    client = tmp_path / "client.json"
    client.write_text("{}")
    path.write_text(f"data_repo: {tmp_path}\ngoogle:\n  client_file: {client}\n  sheet_id: S\n")
    assert load_config(path).google.sheet_id is None


@pytest.mark.parametrize(
    ("old", "new"),
    [("default", "models.default is now models.chat"),
     ("small", "models.small is now models.extraction and models.classification"),
     ("grader", "models.grader is now models.grading")],
)  # fmt: skip
def test_old_model_keys_name_the_new_ones(tmp_path, old, new):
    f = tmp_path / "c.yaml"
    f.write_text(f"data_repo: /x\nmodels:\n  {old}: {{provider: openrouter, model: m}}\n")
    with pytest.raises(ConfigError, match=new):
        load_config(f)


def test_private_models_key_rejected(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("data_repo: /x\nprivate_models: []\n")
    with pytest.raises(ConfigError, match="private model route was removed on 22 Nov"):
        load_config(f)
    f.write_text("data_repo: /x\nflags:\n  private_routing: true\n")
    with pytest.raises(ConfigError, match="removed on 22 Nov"):
        load_config(f)


def test_grader_family_differs(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text(
        "data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: anthropic/x}\n"
        "  grading: {provider: openrouter, model: anthropic/y}\n"
    )
    with pytest.raises(ConfigError, match="different family"):
        load_config(f)
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: anthropic/x}\n")
    cfg = load_config(f)
    assert cfg.model_for("extraction").model == "anthropic/x"  # a missing category uses chat
    with pytest.raises(ConfigError, match="no models.grading"):
        cfg.model_for("grading")
    for chat, grading in [
        ("{provider: openai, model: gpt-4o}", "{provider: openai, model: gpt-4.1}"),
        ("{provider: ollama, model: 'qwen3:8b'}", "{provider: ollama, model: 'qwen3:32b'}"),
        ("{provider: openai, model: gpt-4o}", "{provider: openrouter, model: openai/gpt-5}"),
    ]:  # bare ids: family is the provider for openai, the name before ":" for ollama
        f.write_text(f"data_repo: /x\nmodels:\n  chat: {chat}\n  grading: {grading}\n")
        with pytest.raises(ConfigError, match="different family"):
            load_config(f)
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openai, model: set-me}\n"
                 "  grading: {provider: openai, model: set-me}\n")  # fmt: skip
    load_config(f)


def test_grader_sharing_a_fallback_family_warns(tmp_path, caplog):
    f = tmp_path / "c.yaml"
    f.write_text(
        "data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: anthropic/x,"
        " fallbacks: [google/g]}\n  grading: {provider: openrouter, model: google/y}\n"
    )
    load_config(f)  # a warning, not an error: the fallback only runs when chat is down
    assert "fallback" in caplog.text


def test_off_means_none(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: a/m, reasoning: off}\n")
    assert load_config(f).models["chat"].reasoning == "none"
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: a/m, reasoning: xhigh}\n")
    assert load_config(f).models["chat"].reasoning == "xhigh"


def test_choice_in_grader_family_is_refused(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text(
        "data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: a/m,"
        " choices: [moonshotai/kimi-k3.1-pro]}\n"
        "  grading: {provider: openrouter, model: moonshotai/kimi-k3.1-pro}\n"
    )
    with pytest.raises(ConfigError, match=r"models\.chat\.choices"):
        load_config(f)
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openai, model: gpt-4o, choices: [a/b]}\n")
    with pytest.raises(ConfigError, match="OpenRouter options"):
        load_config(f)


def test_vision_key_is_refused(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("data_repo: /x\nmodels:\n  chat: {provider: openrouter, model: a/m, vision: true}\n")
    with pytest.raises(ConfigError):
        load_config(f)


def _write(tmp_path, raw: str) -> Path:
    f = tmp_path / "c.yaml"
    f.write_text(f"data_repo: {tmp_path}\n{raw}")
    return f


def test_model_mode_needs_flag(tmp_path):
    assert load_config(_write(tmp_path, "")).model_mode == "vendor"
    with pytest.raises(ConfigError, match="local_models"):
        load_config(_write(tmp_path, "model_mode: local_first\n"))
    on = _write(tmp_path, "model_mode: local_only\nflags: {local_models: true}\n")
    assert load_config(on).model_mode == "local_only"
