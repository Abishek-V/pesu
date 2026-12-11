from pathlib import Path

import pytest
from typer.testing import CliRunner

from pesu import __version__
from pesu.cli import app
from pesu.config import Config, load_config


def test_cli_version():
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_config_defaults_when_file_missing(tmp_path: Path):
    assert load_config(tmp_path / "missing.toml") == Config()


def test_config_file_overrides_defaults(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text('mode = "english"\nunknown_key = 1\n')
    cfg = load_config(path)
    assert cfg.mode == "english"
    assert cfg.sample_rate == 16_000


def test_config_transcriber_defaults():
    cfg = Config()
    assert cfg.transcriber == "mlx"
    assert cfg.mlx_model == "mlx-community/whisper-large-v3-turbo"
    assert cfg.hf_model == "vasista22/whisper-tamil-medium"


def test_config_rejects_unknown_transcriber(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text('transcriber = "bogus"\n')
    with pytest.raises(ValueError):
        load_config(path)


def test_config_sounds_default_on(tmp_path: Path):
    assert Config().sounds is True
    path = tmp_path / "config.toml"
    path.write_text("sounds = false\n")
    assert load_config(path).sounds is False


def test_config_rejects_unknown_hotkey(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text('hotkey = "caps_lock"\n')
    with pytest.raises(ValueError):
        load_config(path)


def test_config_codemix_llm_default_off():
    assert Config().codemix_llm is False
