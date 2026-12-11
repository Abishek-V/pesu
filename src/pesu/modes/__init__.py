"""Output modes. One module per mode; each turns transcriber text into text to paste."""

from __future__ import annotations

from pesu.config import Config
from pesu.modes.base import Formatter

__all__ = ["Formatter", "format_text", "get_formatter"]

AVAILABLE = ("tamil", "english", "tanglish", "codemix")


def get_formatter(mode: str, cfg: Config | None = None) -> Formatter:
    """Build the formatter for `mode`. Raises ValueError for a mode that isn't available."""
    cfg = cfg or Config()
    if mode == "tamil":
        from pesu.modes.tamil import TamilMode

        return TamilMode()
    if mode == "english":
        from pesu.modes.english import EnglishMode

        return EnglishMode(model=cfg.english_model)
    if mode == "tanglish":
        from pesu.modes.tanglish import TanglishMode

        return TanglishMode()
    if mode == "codemix":
        if cfg.codemix_llm:
            from pesu.modes.codemix import CodemixLlmMode

            return CodemixLlmMode(model=cfg.english_model)
        from pesu.modes.codemix import CodemixMode

        return CodemixMode()
    raise ValueError(f"unknown or unimplemented mode {mode!r}; available: {AVAILABLE}")


def format_text(text: str, mode: str, cfg: Config | None = None) -> str:
    return get_formatter(mode, cfg).format(text)
