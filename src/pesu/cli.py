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


@app.command()
def transcribe(
    file: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Audio file.")],
    backend: Annotated[
        str | None, typer.Option(help="Transcriber backend: mlx or hf. Default from config.")
    ] = None,
    config_path: Annotated[
        Path, typer.Option("--config", help="Config file to read.")
    ] = CONFIG_PATH,
) -> None:
    """Transcribe an audio file and print the text, load time and transcription time."""
    import time

    from pesu.audio import load_audio
    from pesu.transcribers import BACKENDS, get_transcriber

    cfg = load_config(config_path)
    backend = backend or cfg.transcriber
    if backend not in BACKENDS:
        raise typer.BadParameter(f"expected one of {BACKENDS}", param_hint="--backend")
    model = cfg.mlx_model if backend == "mlx" else cfg.hf_model

    audio = load_audio(file)
    transcriber = get_transcriber(backend, model=model, language=cfg.language)

    start = time.perf_counter()
    transcriber.load()
    load_seconds = time.perf_counter() - start

    result = transcriber.transcribe(audio)
    typer.echo(result.text)
    typer.echo(
        f"backend: {backend}  language: {result.language}  "
        f"load: {load_seconds:.2f}s  transcribe: {result.seconds:.2f}s"
    )


@app.command("format")
def format_(
    text: Annotated[str, typer.Argument(help="Tamil text to format.")],
    mode: Annotated[str | None, typer.Option(help="Output mode. Default from config.")] = None,
    config_path: Annotated[
        Path, typer.Option("--config", help="Config file to read.")
    ] = CONFIG_PATH,
) -> None:
    """Format text in a mode and print the result, load time and format time."""
    import time

    from pesu import modes

    cfg = load_config(config_path)
    mode = mode or cfg.mode
    try:
        formatter = modes.get_formatter(mode, cfg)
    except ValueError as e:
        raise typer.BadParameter(str(e), param_hint="--mode") from e

    start = time.perf_counter()
    formatter.load()
    load_seconds = time.perf_counter() - start

    start = time.perf_counter()
    result = formatter.format(text)
    format_seconds = time.perf_counter() - start
    typer.echo(result)
    typer.echo(f"mode: {mode}  load: {load_seconds:.2f}s  format: {format_seconds:.2f}s")


@app.command()
def paste(
    text: Annotated[str, typer.Argument(help="Text to paste.")],
    delay: Annotated[
        float, typer.Option(min=0, help="Seconds to wait, so you can click into a text field.")
    ] = 3.0,
    restore: Annotated[
        bool, typer.Option(help="Put the previous clipboard back after pasting.")
    ] = True,
) -> None:
    """Paste text at the cursor of the focused app after a delay."""
    import time

    from pesu.inserter import Inserter

    typer.echo(f"Pasting in {delay:g}s, click into a text field...")
    time.sleep(delay)
    try:
        Inserter(restore=restore).insert(text)
    except PermissionError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo("Pasted.")


@app.command("eval")
def eval_(
    clips: Annotated[
        Path, typer.Option(exists=True, file_okay=False, help="Folder of .wav clips.")
    ] = Path("data/bakeoff"),
    out: Annotated[Path, typer.Option(help="Markdown report to write.")] = Path(
        "data/eval/report.md"
    ),
    llm: Annotated[bool, typer.Option(help="Also run codemix through the LLM.")] = True,
    config_path: Annotated[
        Path, typer.Option("--config", help="Config file to read.")
    ] = CONFIG_PATH,
) -> None:
    """Run the eval clips through every mode and write a side-by-side report."""
    from dataclasses import replace

    from pesu import evaluate, modes
    from pesu.audio import load_audio
    from pesu.pipeline import Pipeline

    cfg = load_config(config_path)
    paths = sorted(clips.glob("*.wav"))
    if not paths:
        raise typer.BadParameter(f"no .wav files in {clips}", param_hint="--clips")

    transcriber = Pipeline.from_config(cfg).transcriber
    rules = replace(cfg, codemix_llm=False)
    formatters = {mode: modes.get_formatter(mode, rules) for mode in modes.AVAILABLE}
    if llm:
        formatters["codemix (llm)"] = modes.get_formatter("codemix", replace(cfg, codemix_llm=True))

    typer.echo(f"Loading models, then running {len(paths)} clips...")
    transcriber.load()
    for formatter in formatters.values():
        formatter.load()
    results = evaluate.run_eval({p.name: load_audio(p) for p in paths}, transcriber, formatters)
    model = cfg.mlx_model if cfg.transcriber == "mlx" else cfg.hf_model
    report = evaluate.render_report(
        results,
        {
            "clips": str(clips),
            "transcriber": f"{cfg.transcriber} ({model})",
            "english_model": cfg.english_model,
        },
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    typer.echo(f"Wrote {out}")


@app.command()
def listen(
    mode: Annotated[str | None, typer.Option(help="Starting mode. Default from config.")] = None,
    config_path: Annotated[
        Path, typer.Option("--config", help="Config file to read.")
    ] = CONFIG_PATH,
) -> None:
    """Hold Right Option to dictate; Right Option+M switches mode. Ctrl+C to quit."""
    from pesu import listen as listen_mod
    from pesu.modes import AVAILABLE

    cfg = load_config(config_path)
    mode = mode or cfg.mode
    if mode not in AVAILABLE:
        raise typer.BadParameter(f"expected one of {AVAILABLE}", param_hint="--mode")
    try:
        listen_mod.run_listen(cfg, mode, echo=typer.echo)
    except PermissionError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e


if __name__ == "__main__":
    app()
