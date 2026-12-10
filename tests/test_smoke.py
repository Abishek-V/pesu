from pathlib import Path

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
