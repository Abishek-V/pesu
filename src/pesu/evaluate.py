"""`pesu eval`: run the eval clips through every mode and write a side-by-side markdown report.

There are no reference transcripts, so the report is for reading, not scoring.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

from pesu.modes.base import Formatter
from pesu.transcribers.base import Transcriber


class ModeOutput(NamedTuple):
    label: str
    text: str
    seconds: float


class ClipResult(NamedTuple):
    name: str
    transcript: str
    transcribe_seconds: float
    outputs: list[ModeOutput]


def run_eval(
    clips: Mapping[str, np.ndarray],
    transcriber: Transcriber,
    formatters: Mapping[str, Formatter],
) -> list[ClipResult]:
    """Transcribe each clip once, then format the transcript with every formatter."""
    results = []
    for name, audio in clips.items():
        transcription = transcriber.transcribe(audio)
        outputs = []
        for label, formatter in formatters.items():
            start = time.perf_counter()
            text = formatter.format(transcription.text)
            outputs.append(ModeOutput(label, text, time.perf_counter() - start))
        results.append(ClipResult(name, transcription.text, transcription.seconds, outputs))
    return results


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ") or "—"


def render_report(results: list[ClipResult], settings: Mapping[str, str]) -> str:
    lines = ["# Pesu eval report", ""]
    lines += [f"- {key}: `{value}`" for key, value in settings.items()]
    for clip in results:
        lines += [
            "",
            f"## {clip.name}",
            "",
            f"Transcript ({clip.transcribe_seconds:.2f}s): {_cell(clip.transcript)}",
            "",
            "| mode | output | format |",
            "|---|---|---|",
        ]
        lines += [f"| {o.label} | {_cell(o.text)} | {o.seconds:.2f}s |" for o in clip.outputs]

    if results:
        lines += ["", "## Average format time", "", "| mode | seconds |", "|---|---|"]
        for i, output in enumerate(results[0].outputs):
            mean = sum(clip.outputs[i].seconds for clip in results) / len(results)
            lines.append(f"| {output.label} | {mean:.2f}s |")
    return "\n".join(lines) + "\n"
