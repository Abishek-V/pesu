"""Pipeline: audio -> trim -> transcribe -> format -> paste, wired through the stage interfaces."""

from __future__ import annotations

import time
from collections.abc import Callable
from functools import partial
from typing import NamedTuple

import numpy as np

from pesu.config import Config
from pesu.modes.base import Formatter
from pesu.recorder import SAMPLE_RATE, trim_silence
from pesu.transcribers.base import Transcriber

MIN_SECONDS = 0.3  # shorter clips (after trimming) are taps or noise, not speech


class Result(NamedTuple):
    text: str
    mode: str
    transcribe_seconds: float
    format_seconds: float


class Pipeline:
    def __init__(
        self,
        transcriber: Transcriber,
        make_formatter: Callable[[str], Formatter],
        inserter,
        min_seconds: float = MIN_SECONDS,
    ) -> None:
        self.transcriber = transcriber
        self.make_formatter = make_formatter
        self.inserter = inserter
        self.min_seconds = min_seconds
        self._formatters: dict[str, Formatter] = {}

    @classmethod
    def from_config(cls, cfg: Config) -> Pipeline:
        from pesu.inserter import Inserter
        from pesu.modes import get_formatter
        from pesu.transcribers import get_transcriber

        model = cfg.mlx_model if cfg.transcriber == "mlx" else cfg.hf_model
        transcriber = get_transcriber(cfg.transcriber, model=model, language=cfg.language)
        return cls(transcriber, partial(get_formatter, cfg=cfg), Inserter())

    def formatter(self, mode: str) -> Formatter:
        if mode not in self._formatters:
            self._formatters[mode] = self.make_formatter(mode)
        return self._formatters[mode]

    def warm(self, mode: str) -> None:
        """Load the transcriber and the formatter for `mode`."""
        self.transcriber.load()
        self.formatter(mode).load()

    def run(self, audio: np.ndarray, mode: str) -> Result | None:
        """Transcribe, format and paste `audio`. Returns None when there is no speech."""
        audio = trim_silence(audio)
        if len(audio) < self.min_seconds * SAMPLE_RATE:
            return None
        transcription = self.transcriber.transcribe(audio)
        start = time.perf_counter()
        text = self.formatter(mode).format(transcription.text)
        format_seconds = time.perf_counter() - start
        if text:
            self.inserter.insert(text)
        return Result(text, mode, transcription.seconds, format_seconds)
