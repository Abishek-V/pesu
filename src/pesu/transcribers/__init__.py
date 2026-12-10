"""Transcriber backends. One module per backend; heavy libraries load only in `load()`."""

from __future__ import annotations

from pesu.config import BACKENDS
from pesu.transcribers.base import Transcriber, Transcription

__all__ = ["BACKENDS", "Transcriber", "Transcription", "get_transcriber"]


def get_transcriber(name: str, model: str | None = None, language: str = "ta") -> Transcriber:
    """Build the backend called `name`. Raises ValueError for an unknown name."""
    if name == "mlx":
        from pesu.transcribers.mlx import MlxTranscriber as cls
    elif name == "hf":
        from pesu.transcribers.hf import HfTranscriber as cls
    else:
        raise ValueError(f"unknown backend {name!r}; expected one of {BACKENDS}")
    return cls(model=model, language=language)
