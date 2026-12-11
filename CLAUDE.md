# Pesu

Local, macOS-only Tamil dictation. Hold **Right Option**, speak Tamil, release, and the text is pasted at the cursor in the chosen mode.

Modes: `tamil`, `english`, `tanglish`, `codemix`.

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

## Decisions so far

- **Numbers** (`modes/numbers.py`, word lists in `modes/data/*.toml`): spoken Tamil numbers and Tamil numerals become digits. Indian grouping (`12,50,000`) applies to numbers of 5 or more digits; numbers of 4 or fewer digits, such as years, stay plain. Digit runs that start with 0 or have 10+ digits are left alone. A lone single digit stays a word, and `ஒரு` counts as a number only before a scale word.
- **`english` mode**: cleans with `tamil` mode first, then translates with `english_model` (default `mlx-community/sarvam-translate-mlx-4bit`, Gemma 3 4B fine-tuned for Indic translation, GPL-3.0). We chose 4-bit; 8-bit was declined.
  - The model's MLX chat template keeps only the text after the last `": "` in the system message and never opens the model turn. `english.py` handles both, so keep `SYSTEM_PROMPT` ending in `Target language: English`.
  - The model misreads Indian grouping, so numbers go in ungrouped and its answer is regrouped Indian-style.
- **`pesu format TEXT [--mode]`** prints a mode's output with load and format times, for manual checks.
- **Inserter** (`inserter.py`, pyobjc): puts the text on the clipboard, posts Cmd+V with Command as the only flag (so a held Option can't leak in), then restores the previous clipboard (every item and type) after 0.5 s, unless something else changed it first. Pasted text is marked `org.nspasteboard.TransientType` so clipboard managers skip it.
  - Posting keys needs Accessibility permission for the host app (the terminal, for now). Without it, `insert()` raises `PermissionError` and leaves the text on the clipboard.
- **`pesu paste TEXT [--delay 3] [--no-restore]`** pastes into the focused app after a delay, for manual checks.
- **`pesu listen`** (`hotkey.py`, `pipeline.py`, `listen.py`): hold Right Option to dictate; Right Option+M cycles through `modes.AVAILABLE` and prints the mode.
  - The hotkey is a Quartz event tap on the main thread using raw key codes, not pynput: no new dependency, and no keyboard-layout lookups off the main thread (a known crash on macOS 14+).
  - Right Option+M is swallowed (no "µ" typed). Any other key while Right Option is held passes through and discards the clip. The tap callback always passes keys on if it fails.
  - Threads: the tap on main only queues actions; a controller thread starts/stops the recorder; one worker thread owns the models and does all loading and inference (keeps MLX on one thread).
  - Sounds: `Tink` at start, `Pop` at stop, via `afplay`; `sounds = false` turns them off. Clips under 0.3 s after trimming are ignored.
  - Needs Accessibility and Input Monitoring for the terminal; `check_permissions()` asks macOS to prompt, then fails with the panes to enable.
- **`codemix` mode** (`modes/codemix.py`, `modes/data/codemix_lexicon.toml`): cleans with `tamil`, then swaps English loanwords written in Tamil script for English (~240 words, several Tamil spellings each). A listed suffix stays attached with a hyphen (`office-ல`); anything else is left alone, so `கார்த்திக்` never becomes "car". Native Tamil words that happen to mean the same thing (சம்பளம், சட்டை) are deliberately not in the lexicon.
  - `codemix_llm = true` uses `CodemixLlmMode` (Sarvam-Translate via `english_model`) instead. **It doesn't work with Sarvam:** every target phrasing we tried, even plain `Tamil`, came back as full English. Leave it off unless `english_model` becomes a general instruct model.
- **`tanglish` mode** (`modes/tanglish.py`, `modes/data/tanglish_rules.toml`): `codemix` first, then each run of Tamil characters goes to ISO 15919 with indic-transliteration's `tamil_superscripted` scheme (its `tamil` scheme guesses voiced consonants: க → gha), then through ordered regex rules to chat spelling (thamizh, adhu, nandri, pesu). Latin, digits and punctuation are never transliterated (the library would turn `.` into `।`).
- **`pesu eval [--clips] [--out] [--no-llm]`** transcribes `data/bakeoff/*.wav` once and writes every mode's output side by side to `data/eval/report.md`. There are no reference transcripts, so it's for reading, not scoring. The bake-off clips contain no English loanwords.
- **M4 acceptance:** the 5-sentence <2 s benchmark was skipped by choice. Spot checks on an M5 took 0.3–0.5 s per sentence once the model was loaded.

## Status

| Module | Description | Status |
|---|---|---|
| M0 | Project scaffold (uv, ruff, pytest, src layout), typer CLI, config loader with defaults | Done |
| M1 | Recorder (sounddevice, 16 kHz mono, in memory), energy-based silence trimmer, `pesu record` | Done |
| M2 | Transcriber interface, `mlx` (mlx-whisper) and `hf` (transformers on MPS) backends, `pesu transcribe` | Done |
| M3 | Formatter interface + `tamil` mode | Done |
| M4 | `english` mode | Done |
| M5 | Inserter (paste at cursor), `pesu paste` | Done |
| M6 | Right Option hotkey + pipeline wiring, `pesu listen` | Done |
| M7 | `tanglish` + `codemix` modes, `pesu eval` | Done |
| M8 | TBD | Not started |
