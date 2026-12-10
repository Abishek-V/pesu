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


if __name__ == "__main__":
    app()
