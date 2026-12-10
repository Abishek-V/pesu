"""Pesu command-line interface."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import typer

from pesu import __version__
from pesu.config import CONFIG_PATH, load_config

app = typer.Typer(help="Local Tamil dictation for macOS.", no_args_is_help=True)


@app.command()
def version() -> None:
    """Print the Pesu version."""
    typer.echo(__version__)


@app.command()
def config(
    path: Annotated[Path, typer.Option(help="Config file to read.")] = CONFIG_PATH,
) -> None:
    """Show the effective config (file values merged over defaults)."""
    cfg = load_config(path)
    typer.echo(f"# {path}{'' if path.exists() else ' (not found, using defaults)'}")
    for key, value in asdict(cfg).items():
        typer.echo(f"{key} = {value!r}")


@app.command()
def record(
    seconds: Annotated[float, typer.Option(min=0.1, help="How long to record.")] = 5.0,
    out: Annotated[Path, typer.Option(help="WAV file to write.")] = Path("clip.wav"),
    trim: Annotated[bool, typer.Option(help="Trim leading/trailing silence.")] = True,
) -> None:
    """Record from the microphone for a fixed time and save a 16 kHz mono WAV."""
    import soundfile as sf

    from pesu.recorder import SAMPLE_RATE, Recorder, trim_silence

    typer.echo(f"Recording {seconds:g}s...")
    audio = Recorder().record(seconds)
    if trim:
        audio = trim_silence(audio)
    sf.write(out, audio, SAMPLE_RATE, subtype="PCM_16")
    typer.echo(f"Wrote {out} ({len(audio) / SAMPLE_RATE:.2f}s)")


if __name__ == "__main__":
    app()
