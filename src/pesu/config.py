"""Load Pesu config from ~/.config/pesu/config.toml, falling back to defaults."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "pesu" / "config.toml"

MODES = ("tamil", "english", "tanglish", "codemix")


@dataclass(frozen=True)
class Config:
    mode: str = "tamil"
    hotkey: str = "right_option"
    transcriber: str = "mlx_whisper"
    model: str = "mlx-community/whisper-large-v3-turbo"
    language: str = "ta"
    sample_rate: int = 16_000


def load_config(path: Path | None = None) -> Config:
    """Read config from `path` (default CONFIG_PATH). Missing file or keys use defaults.

    Unknown keys are ignored. Raises ValueError for an unknown mode.
    """
    path = path or CONFIG_PATH
    data: dict = {}
    if path.exists():
        with path.open("rb") as f:
            data = tomllib.load(f)

    known = {f.name for f in fields(Config)}
    cfg = Config(**{k: v for k, v in data.items() if k in known})
    if cfg.mode not in MODES:
        raise ValueError(f"unknown mode {cfg.mode!r}; expected one of {MODES}")
    return cfg
