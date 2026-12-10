# Pesu

Local, macOS-only Tamil dictation. Hold **Right Option**, speak Tamil, release, and the text is pasted at the cursor in the chosen mode.

Modes: `tamil`, `english` (now); `tanglish`, `codemix` (later).

Everything runs locally. No cloud APIs.

## Stack

- Python 3.11+
- Managed with `uv` (`uv sync`, `uv run ...`, `uv add ...`)
- Package lives in `src/pesu/` (src layout)
- macOS only. Don't add cross-platform shims.

## Architecture

The pipeline is: **Recorder → Transcriber → Formatter → Inserter**. Each stage is an interface; concrete implementations sit behind it so backends and modes can be swapped from config.

| Interface | Contract | Implementations |
|---|---|---|
| `Recorder` | Records while the hotkey is held. Returns a `float32` mono numpy array at **16 kHz**. | — |
| `Transcriber` | audio → `(text, language, seconds)` | One class per backend in `src/pesu/transcribers/` |
| `Formatter` | `(text, mode)` → `str` | One class per mode in `src/pesu/modes/` |
| `Inserter` | Pastes a string at the current cursor position. | — |

Rules for the interfaces:
- Keep the contracts exact. Recorder output is always float32, mono, 16 kHz; resample inside the recorder, not downstream.
- A new backend means a new file in `transcribers/`. A new mode means a new file in `modes/`. Don't add branches to existing classes.
- Stages talk only through these interfaces, so each one can be tested alone with fakes.

## Config

User config lives at `~/.config/pesu/config.toml`. Read it with `tomllib` (stdlib). Code must work with sensible defaults when the file or a key is missing.

## Working rules

- **Before saying a module is done**, run both and make sure they pass:
  ```sh
  uv run ruff check . && uv run ruff format --check .
  uv run pytest
  ```
- **Ask before adding a dependency.** Say what it is and why, and wait for a yes before `uv add`.
- **Keep diffs small.** One module or one concern per change. No drive-by refactors.
- Tests go in `tests/`. Tests must not need a microphone, the network, or accessibility permissions; use fakes for hardware and OS calls.

## Status

| Module | Description | Status |
|---|---|---|
| M0 | Project scaffold (uv, ruff, pytest, src layout), typer CLI, config loader with defaults | Done |
| M1 | Recorder (sounddevice, 16 kHz mono, in memory), energy-based silence trimmer, `pesu record` | Done |
| M2 | Transcriber interface, `mlx` (mlx-whisper) and `hf` (transformers on MPS) backends, `pesu transcribe` | Done |
| M3 | Formatter interface + `tamil` mode | Not started |
| M4 | `english` mode | Not started |
| M5 | Inserter (paste at cursor) | Not started |
| M6 | Right Option hotkey + pipeline wiring | Not started |
| M7 | `tanglish` mode | Not started |
| M8 | `codemix` mode | Not started |
| M9 | TBD | Not started |
