"""Output modes. One module per mode; each turns transcriber text into text to paste."""

from __future__ import annotations

from pesu.modes.base import Formatter

__all__ = ["Formatter", "format_text", "get_formatter"]

AVAILABLE = ("tamil",)


def get_formatter(mode: str) -> Formatter:
    """Build the formatter for `mode`. Raises ValueError for a mode that isn't available."""
    if mode == "tamil":
        from pesu.modes.tamil import TamilMode as cls
    else:
        raise ValueError(f"unknown or unimplemented mode {mode!r}; available: {AVAILABLE}")
    return cls()


def format_text(text: str, mode: str) -> str:
    return get_formatter(mode).format(text)
