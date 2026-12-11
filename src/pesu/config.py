"""Load Pesu config from ~/.config/pesu/config.toml, falling back to defaults."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "pesu" / "config.toml"

MODES = ("tamil", "english", "tanglish", "codemix")
BACKENDS = ("mlx", "hf")
HOTKEYS = ("right_option",)


@dataclass(frozen=True)
class Config:
    mode: str = "tamil"
    hotkey: str = "right_option"
    transcriber: str = "mlx"
    mlx_model: str = "mlx-community/whisper-large-v3-turbo"
    hf_model: str = "vasista22/whisper-tamil-medium"
    english_model: str = "mlx-community/sarvam-translate-mlx-4bit"
    codemix_llm: bool = False  # codemix through english_model instead of the lexicon
    language: str = "ta"
    sample_rate: int = 16_000
    sounds: bool = True


def load_config(path: Path | None = None) -> Config:
    """Read config from `path` (default CONFIG_PATH). Missing file or keys use defaults.

    Unknown keys are ignored. Raises ValueError for an unknown mode, transcriber or hotkey.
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
    if cfg.transcriber not in BACKENDS:
        raise ValueError(f"unknown transcriber {cfg.transcriber!r}; expected one of {BACKENDS}")
    if cfg.hotkey not in HOTKEYS:
        raise ValueError(f"unknown hotkey {cfg.hotkey!r}; expected one of {HOTKEYS}")
    return cfg
