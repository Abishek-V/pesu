# Pesu

Local, macOS-only Tamil dictation. Hold **Right Option**, speak Tamil, release, and the text is
pasted at your cursor in any app (Notes, Slack, the browser, your editor). Speech recognition,
cleanup and translation all run on your Mac; nothing is sent to a cloud API.

Pesu has four output modes. Here is the same spoken sentence in each
("ம்ம் நாளைக்கு மீட்டிங் இருக்கு, ஆபீஸ்ல பத்து மணிக்கு வா"):

| Mode | Output |
|---|---|
| `tamil` | நாளைக்கு மீட்டிங் இருக்கு, ஆபீஸ்ல 10 மணிக்கு வா. |
| `english` | There's a meeting tomorrow, come to the office at 10 o'clock. |
| `tanglish` | naalaikku meeting irukku, office-la 10 manikku vaa. |
| `codemix` | நாளைக்கு meeting இருக்கு, office-ல 10 மணிக்கு வா. |

## Contents

- [Requirements](#requirements)
- [Install](#install)
- [Models](#models)
- [macOS permissions](#macos-permissions)
- [Dictating with `pesu listen`](#dictating-with-pesu-listen)
- [Modes in detail](#modes-in-detail)
- [Configuration](#configuration)
- [Commands](#commands)
- [Customising without code](#customising-without-code)
- [Eval report](#eval-report)
- [Development](#development)
- [Troubleshooting](#troubleshooting)

## Requirements

- macOS on Apple Silicon (M1 or later). The default speech and translation models run on MLX,
  which needs Apple Silicon.
- Python 3.11 or later (the repo pins 3.12 in `.python-version`; `uv` installs it for you).
- [uv](https://docs.astral.sh/uv/) for installing and running.
- A microphone.
- About 5 GB of free disk for the models. With `english` mode loaded, the models use a few GB of
  memory; 16 GB of RAM or more is comfortable.

## Install

```sh
# 1. Install uv, if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Get the code and install dependencies into .venv
git clone <repo-url> pesu
cd pesu
uv sync

# 3. Check it runs
uv run pesu version
uv run pesu --help
```

All commands below are run from the repo folder with `uv run pesu ...`.

## Models

Models download from Hugging Face the first time they are used and are cached in
`~/.cache/huggingface`. Nothing else needs to be installed.

| Model | Used for | Size (approx.) |
|---|---|---|
| `mlx-community/whisper-large-v3-turbo` | Speech to text (default, `transcriber = "mlx"`) | 1.6 GB |
| `vasista22/whisper-tamil-medium` | Speech to text, only with `transcriber = "hf"` | 3 GB |
| `mlx-community/sarvam-translate-mlx-4bit` | `english` mode (Gemma 3 4B fine-tuned for Indic translation, **GPL-3.0**) | 2.5 GB |

`tamil`, `tanglish` and `codemix` need no model beyond speech to text.

To download and warm up ahead of time:

```sh
uv run pesu transcribe data/bakeoff/01.wav             # speech model
uv run pesu format "வணக்கம்" --mode english            # translation model
```

## macOS permissions

macOS grants these to the **app you run Pesu from** (Terminal, iTerm, Ghostty, VS Code, ...), not
to Pesu itself. Open **System Settings → Privacy & Security** and enable your terminal app under:

| Permission | Needed for |
|---|---|
| **Microphone** | Recording (macOS asks the first time you record) |
| **Accessibility** | Pasting (Pesu presses Cmd+V for you) and the hotkey |
| **Input Monitoring** | Seeing the Right Option hotkey |

After changing Accessibility or Input Monitoring, **quit and reopen the terminal**; the change does
not apply to an already running terminal.

If a permission is missing, `pesu listen` asks macOS to show its prompt and exits with a message
like:

```
Pesu needs Accessibility permission. In System Settings > Privacy & Security > Accessibility,
enable the app running Pesu (your terminal), then quit and reopen the terminal.
```

## Dictating with `pesu listen`

```sh
uv run pesu listen                  # starts in the mode from config (default: tamil)
uv run pesu listen --mode english   # or pick the starting mode
```

Wait for `Ready`, then switch to any app:

| Action | What happens |
|---|---|
| **Hold Right Option** | Recording starts (you hear "Tink"). |
| **Release Right Option** | Recording stops ("Pop"), then the speech is transcribed, formatted in the current mode and pasted at the cursor. |
| **Right Option + M** | Switches to the next mode: tamil → english → tanglish → codemix → tamil. The terminal prints the new mode. No "µ" is typed. |
| Any other key while holding Right Option | Cancels the recording, and the key works as normal (so Option special characters still work). |
| **Ctrl+C** in the terminal | Quits. |

Sample terminal output:

```
Loading models (mode: tamil)...
Ready. Hold Right Option to dictate, Right Option+M to switch mode. Ctrl+C to quit.
[tamil] 0.62s + 0.00s  நாளைக்கு மீட்டிங் இருக்கு.
mode: english
[english] 0.58s + 0.41s  There's a meeting tomorrow.
```

The two times are transcription and formatting. The first switch to `english` loads the
translation model, so give it a few seconds.

How pasting works: Pesu puts the text on the clipboard, presses Cmd+V, and half a second later puts
back whatever was on your clipboard before (text, images, rich text). If you copy something else in
that half second, your copy is kept. Pasted text is marked so clipboard managers don't record it.

## Modes in detail

Every mode starts from the raw Whisper transcript.

- **`tamil`**: rule-based cleanup.
  - Removes filler words (ம்ம், அப்புறம் at the start of a sentence, ...) and stutters
    ("நான் நான்" → "நான்"), but keeps grammatical doubling ("மெல்ல மெல்ல").
  - Spoken numbers and Tamil numerals become digits. Numbers of 5 or more digits use Indian
    grouping: "இந்த வீடு ஐம்பது லட்சம் ரூபாய்" → "இந்த வீடு 50,00,000 ரூபாய்." Years and other
    numbers of 4 or fewer digits stay plain.
  - Adds a full stop if the sentence has no end punctuation.
- **`english`**: cleans with `tamil`, then translates with Sarvam-Translate (temperature 0), and
  strips anything the model adds around the translation ("Here is the translation:", quotes,
  notes). Names and numbers are kept; Indian grouping is restored on the output.
- **`codemix`**: cleans with `tamil`, then writes English loanwords in English: "மீட்டிங்" →
  "meeting". The lexicon has about 240 words. A common Tamil ending stays attached with a hyphen
  ("ஆபீஸ்ல" → "office-ல"). Words that merely start like a loanword are left alone
  ("கார்த்திக்" is not "car").
  - `codemix_llm = true` routes codemix through the translation model instead. **This does not
    work with Sarvam-Translate**: it always translates to English. Leave it off unless you set
    `english_model` to a general instruction-following model.
- **`tanglish`**: runs `codemix`, then writes the remaining Tamil in chat-style Latin letters:
  "தமிழ்" → "thamizh", "அது" → "adhu", "நன்றி" → "nandri", "பேசு" → "pesu". English words,
  digits and punctuation are left as they are.

## Configuration

Pesu reads `~/.config/pesu/config.toml`. The file is optional: a missing file or key uses the
default. Only top-level keys are read (no `[sections]`); unknown keys are ignored.

| Key | Default | Meaning |
|---|---|---|
| `mode` | `"tamil"` | Starting mode: `tamil`, `english`, `tanglish` or `codemix`. |
| `hotkey` | `"right_option"` | The dictation key. Only `right_option` is supported. |
| `transcriber` | `"mlx"` | Speech-to-text backend: `mlx` (mlx-whisper) or `hf` (transformers on the GPU via MPS). |
| `mlx_model` | `"mlx-community/whisper-large-v3-turbo"` | Model for the `mlx` backend. |
| `hf_model` | `"vasista22/whisper-tamil-medium"` | Model for the `hf` backend. |
| `english_model` | `"mlx-community/sarvam-translate-mlx-4bit"` | mlx-lm model for `english` (and `codemix_llm`). |
| `codemix_llm` | `false` | Use the LLM instead of the lexicon for `codemix` (see above). |
| `language` | `"ta"` | Language code passed to Whisper. |
| `sample_rate` | `16000` | Recording sample rate in Hz. Keep 16000; the models expect it. |
| `sounds` | `true` | Play the start/stop sounds. |

Example:

```toml
mode = "tanglish"
transcriber = "mlx"
sounds = true
```

An unknown `mode`, `transcriber` or `hotkey` value is an error. To see the settings in effect:

```sh
uv run pesu config
```

## Commands

Commands that read config take `--config PATH` to use a different file.

| Command | What it does | Example |
|---|---|---|
| `pesu listen [--mode M]` | The dictation daemon (see above). | `uv run pesu listen --mode codemix` |
| `pesu record [--seconds 5] [--out clip.wav] [--trim/--no-trim]` | Records from the mic for a fixed time and saves a 16 kHz mono WAV, trimming silence by default. | `uv run pesu record --seconds 4` |
| `pesu transcribe FILE [--backend mlx\|hf]` | Transcribes an audio file; prints the text, load time and transcription time. | `uv run pesu transcribe clip.wav` |
| `pesu format TEXT [--mode M]` | Formats Tamil text in a mode; prints the result, load time and format time. | `uv run pesu format "நாளைக்கு மீட்டிங் இருக்கு" --mode tanglish` |
| `pesu paste TEXT [--delay 3] [--restore/--no-restore]` | Waits, then pastes the text into the focused app. Useful to check Accessibility. | `uv run pesu paste "வணக்கம்"` |
| `pesu eval [--clips DIR] [--out FILE] [--llm/--no-llm]` | Runs clips through every mode and writes a markdown report (see below). | `uv run pesu eval --no-llm` |
| `pesu config [--path FILE]` | Shows the effective config. | `uv run pesu config` |
| `pesu version` | Prints the version. | `uv run pesu version` |

A quick end-to-end check without the hotkey:

```sh
uv run pesu record --seconds 4 --out clip.wav     # say something in Tamil
uv run pesu transcribe clip.wav
uv run pesu format "<the text it printed>" --mode english
```

## Customising without code

The word lists and rules are TOML files in `src/pesu/modes/data/`. Edit them and restart
`pesu listen`; no code changes needed.

| File | Controls |
|---|---|
| `tamil_fillers.toml` | Filler words removed anywhere or at the start of a sentence, and words whose doubling is kept. |
| `tamil_numbers.toml` | Number words (units, tens, scales such as லட்சம், கோடி). |
| `codemix_lexicon.toml` | English loanwords and every Tamil spelling Whisper produces for them, plus the endings kept as `-ல`. Add a spelling when a loanword isn't converted. |
| `tanglish_rules.toml` | Ordered spelling rules from ISO 15919 to chat style (`ḻ` → `zh`, `ā` → `aa`, ...). |

## Eval report

```sh
uv run pesu eval                                   # clips in data/bakeoff, writes data/eval/report.md
uv run pesu eval --clips my_clips --out my_report.md --no-llm
```

Each `.wav` clip is transcribed once, and the transcript goes through every mode (plus
`codemix (llm)` unless `--no-llm`). The report shows the outputs side by side with timings, and the
average format time per mode. There are no reference transcripts, so it is for reading, not
scoring. To evaluate your own speech, record clips with `pesu record` into a folder and pass it
with `--clips`.

## Development

```sh
uv sync                                               # includes dev tools (ruff, pytest)
uv run ruff check . && uv run ruff format --check .   # lint and format check
uv run pytest                                         # tests
```

The tests need no microphone, network or macOS permissions; hardware, OS calls and models are
replaced with fakes.

The pipeline is **Recorder → Transcriber → Formatter → Inserter**, each behind an interface:

| Stage | Contract | Code |
|---|---|---|
| Recorder | Records while the key is held; returns float32 mono audio at 16 kHz. | `src/pesu/recorder.py` |
| Transcriber | audio → (text, language, seconds). One class per backend. | `src/pesu/transcribers/` |
| Formatter | text → text for one mode. One class per mode. | `src/pesu/modes/` |
| Inserter | Pastes a string at the cursor. | `src/pesu/inserter.py` |

The wiring lives in `pipeline.py` (stages), `hotkey.py` (Quartz event tap) and `listen.py`
(threads: the key listener on the main thread, a controller thread for the mic, and one worker
thread that loads and runs all models). Config is in `config.py`, the CLI in `cli.py`.

- **New speech backend:** add a file in `src/pesu/transcribers/` subclassing `Transcriber`, and
  register it in `transcribers/__init__.py` and `BACKENDS` in `config.py`.
- **New mode:** add a file in `src/pesu/modes/` subclassing `Formatter`, and register it in
  `get_formatter` and `AVAILABLE` in `modes/__init__.py`. It then appears in the Right Option+M
  cycle and in `pesu eval`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Nothing is pasted | Enable your terminal under Accessibility, then restart it. Check with `uv run pesu paste "test"`. If pasting fails, the text is left on the clipboard; press Cmd+V. |
| The hotkey does nothing | Enable your terminal under Input Monitoring (and Accessibility), then restart it. |
| `[tamil] (no speech)` | The recording was under 0.3 s or too quiet. Hold the key a little longer and speak closer to the mic. |
| `error: can't record: ...` | Another app may be using the mic, or Microphone permission is off. |
| The first dictation or mode switch is slow | Models load on first use; later ones take under a second. |
| `unknown mode ...` / `unknown transcriber ...` / `unknown hotkey ...` | Fix the value in `~/.config/pesu/config.toml` (see [Configuration](#configuration)). |
| A setting in config.toml has no effect | Keys must be top level, not inside a `[section]`. Check with `uv run pesu config`. |
| Poor transcripts | Try `transcriber = "hf"` (Tamil-specific Whisper), and speak in a quiet room. |
