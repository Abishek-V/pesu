"""Transcriber interface: audio -> (text, language, seconds)."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import ClassVar, NamedTuple

import numpy as np


class Transcription(NamedTuple):
    text: str
    language: str
    seconds: float  # time spent transcribing, excluding model load


class Transcriber(ABC):
    """Base class for backends. Audio in is float32, mono, 16 kHz.

    The model is loaded once, on the first `load()` or `transcribe()` call.
    """

    name: ClassVar[str]
    default_model: ClassVar[str]

    def __init__(self, model: str | None = None, language: str = "ta") -> None:
        self.model = model or self.default_model
        self.language = language
        self._loaded = False

    @property
    def loaded(self) -> bool:
        return self._loaded

    def load(self) -> None:
        """Load the model. Does nothing if it is already loaded."""
        if not self._loaded:
            self._load()
            self._loaded = True

    def transcribe(self, audio: np.ndarray) -> Transcription:
        self.load()
        start = time.perf_counter()
        text, language = self._transcribe(audio)
        seconds = time.perf_counter() - start
        return Transcription(text.strip(), language, seconds)

    @abstractmethod
    def _load(self) -> None: ...

    @abstractmethod
    def _transcribe(self, audio: np.ndarray) -> tuple[str, str]:
        """Return (text, language)."""
