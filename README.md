# Pesu - Tamil voice dictation for macOS, fully local, privacy-first.

**Speak and get Tamil text at your cursor. Private by design: everything runs locally on your Mac.**

Hold **Right Option**, say a sentence in Tamil, release, and Pesu pastes it into whatever app you
are typing in: Notes, Slack, your browser, your editor. It can paste clean Tamil, an English
translation, Tanglish, or Tamil with the English loanwords written in English.


![Dictating Tamil into Notes with Pesu](docs/demo/pesu_demo_img1.png)

<!-- TODO: record docs/demo/demo.gif (see docs/demo/RECORDING.md), then replace the line below with:
![Dictating Tamil into Notes with Pesu](docs/demo/demo.gif) -->
> **Demo GIF coming soon.** Hold Right Option, speak, release, and the text appears in Notes.


## Workflow

[![Architecture diagram of abishek-v/pesu](https://gitdiagram.com/abishek-v/pesu/diagram.png)](https://gitdiagram.com/abishek-v/pesu?utm_source=readme&utm_medium=picture)

## Contents

- [Why privacy matters](#why-privacy-matters)
- [Features](#features)
- [Requirements](#requirements)
- [Install](#install)
- [Usage](#usage)
- [How it works](#how-it-works)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Reference](#reference): configuration, commands, customising, limitations, troubleshooting
- [License](#license)

## Why privacy matters

Dictation hears everything you say near your keyboard: messages to family, work you're not allowed
to share, passwords said out loud by mistake. Most dictation tools send that audio to a server to be
transcribed, so you have to trust whoever runs the server with your voice.

Pesu doesn't need that trust:

- **No audio leaves your Mac.** Speech recognition (Whisper) and translation (Sarvam-Translate) run
  locally on Apple Silicon through MLX. Pesu has no servers, no accounts, no analytics and no
  network code of its own.
- **Audio is never saved.** A recording lives in memory only until it's transcribed. Pesu writes
  audio to disk only when you run `pesu record` yourself.
- **The only network use is downloading the models.** The first time a model is used, it comes from
  Hugging Face; after that it loads from `~/.cache/huggingface`. The Hugging Face library still
  checks the Hub for updated model files when a model loads; those checks never include your
  audio or text. To stop even that, run Pesu fully offline:

  ```sh
  HF_HUB_OFFLINE=1 uv run pesu listen
  ```

- **The clipboard is borrowed, not kept.** Pesu pastes through the clipboard, then restores what
  was there before after half a second. The pasted text is marked as transient, so clipboard
  managers that respect the marker don't store your dictation.

The transcribed text is printed in the terminal running Pesu, so it stays in that window's
scrollback until you clear it.

## Features

- **Hold-to-talk anywhere.** One key, Right Option, works in any app that accepts typing.
- **Four output modes**, switched with Right Option+M while dictating:

### Sample Text : "ம்ம் நாளைக்கு மீட்டிங் இருக்கு, ஆபீஸ்ல பத்து மணிக்கு வா"

  | Mode | Output |
  |---|---|
  | `tamil` | நாளைக்கு மீட்டிங் இருக்கு, ஆபீஸ்ல 10 மணிக்கு வா. |
  | `english` | There's a meeting tomorrow, come to the office at 10 o'clock. |
  | `tanglish` | naalaikku meeting irukku, office-la 10 manikku vaa. |
  | `codemix` | நாளைக்கு meeting இருக்கு, office-ல 10 மணிக்கு வா. |

- **Cleanup built in.** Fillers (ம்ம்) and stutters ("நான் நான்") are removed, while grammatical
  doubling ("மெல்ல மெல்ல") is kept. Spoken numbers become digits with Indian grouping:
  "ஐம்பது லட்சம்" → "50,00,000".
- **Fast.** On an Apple M5, a sentence is transcribed in about 0.4–0.8 s and translated in about
  0.4 s once the models are loaded. The rule-based modes take no measurable time.
- **Editable without code.** Fillers, number words, the loanword list and Tanglish spelling rules
  are plain TOML files.
- **Safe with your keyboard.** Option shortcuts and special characters keep working, and if the
  key listener ever fails it passes your keys through instead of swallowing them.

## Requirements

- macOS on **Apple Silicon** (M1 or later). The models run on MLX, which needs Apple Silicon.
- A microphone.
- About **5 GB of free disk** for the models. 16 GB of RAM or more is comfortable with `english`
  mode loaded.
- Python 3.11 or later. You don't need to install it yourself: `uv` fetches the pinned version.

## Install

```sh
git clone https://github.com/Abishek-V/pesu.git
cd pesu
./scripts/install.sh
```

The script:
1. installs [uv](https://docs.astral.sh/uv/) if you don't have it;
2. installs the exact dependency versions in `uv.lock`;
3. checks that `pesu` runs;
4. downloads the models (about 4 GB) into `~/.cache/huggingface`.

Pass `--no-models` to skip the download; the models then download the first time you use them.
Re-running the script is safe.

<details>
<summary>Manual install, or without uv</summary>

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh   # then open a new terminal
uv sync                 # creates .venv and installs everything
uv run pesu version     # should print 0.1.0
```

Without uv, use Python 3.11+ (macOS's built-in `python3` is too old) and the pinned
`requirements.txt`, exported from `uv.lock`:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt && pip install --no-deps -e .
pesu version
```

</details>

| Model | Used for | Size |
|---|---|---|
| `mlx-community/whisper-large-v3-turbo` | Speech to text (default) | ~1.6 GB |
| `mlx-community/sarvam-translate-mlx-4bit` | `english` mode. Gemma 3 4B fine-tuned for Indic translation, **GPL-3.0**. | ~2.5 GB |
| `vasista22/whisper-tamil-medium` | Speech to text, only with `transcriber = "hf"` | ~3 GB |

### macOS permissions

macOS grants these to the **app you run Pesu from** (Terminal, iTerm, Ghostty, VS Code, ...), not to
Pesu. Open **System Settings → Privacy & Security** and enable your terminal app under each of:

| Permission | Needed for |
|---|---|
| **Microphone** | Recording. macOS asks the first time. |
| **Accessibility** | Pasting (Pesu presses Cmd+V) and the hotkey. |
| **Input Monitoring** | Seeing the Right Option key. |

Then **quit and reopen the terminal**; a terminal that is already running doesn't get the change.
To check pasting on its own, run this and click into a text field within 3 seconds:

```sh
uv run pesu paste "வணக்கம்"
```

## Usage

Run every command from the `pesu` folder.

```sh
uv run pesu listen                  # starts in the mode from config (default: tamil)
uv run pesu listen --mode english   # or choose the starting mode
```

Wait for `Ready`, click into a text field, then:

| Action | What happens |
|---|---|
| **Hold Right Option** | Recording starts (you hear "Tink"). |
| **Release Right Option** | Recording stops ("Pop"). The speech is transcribed, formatted in the current mode and pasted at the cursor. |
| **Right Option+M** | Switches to the next mode (tamil → english → tanglish → codemix → tamil) and prints it. No "µ" is typed. |
| Any other key while holding Right Option | Cancels the recording. The key works as normal. |
| **Ctrl+C** in the terminal | Quits. |

The terminal shows each dictation with its transcription and formatting times:

```
Loading models (mode: tamil)...
Ready. Hold Right Option to dictate, Right Option+M to switch mode. Ctrl+C to quit.
[tamil] 0.62s + 0.00s  நாளைக்கு மீட்டிங் இருக்கு.
mode: english
[english] 0.58s + 0.41s  There's a meeting tomorrow.
```

The first switch to `english` loads the translation model, so give it a few seconds.

You can also try a mode on typed text, with no microphone:

```console
$ uv run pesu format "எனக்கு ஒரு காபி வேணும், டைம் இல்ல" --mode codemix
எனக்கு ஒரு coffee வேணும், time இல்ல.
```

### Modes

- **`tamil`**: rule-based cleanup of the transcript. It removes fillers and stutters, turns spoken
  numbers and Tamil numerals into digits (Indian grouping from 5 digits up, so years stay plain),
  and adds a full stop if the sentence has none.
- **`english`**: cleans with `tamil`, then translates with Sarvam-Translate. Anything the model adds
  around the translation ("Here is the translation:", quotes) is stripped.
- **`codemix`**: cleans with `tamil`, then writes English loanwords in English ("மீட்டிங்" →
  "meeting") from a list of about 240 words. A common Tamil ending stays attached with a hyphen
  ("ஆபீஸ்ல" → "office-ல"). Names that only look like loanwords (கார்த்திக் is not "car") are left alone.
- **`tanglish`**: runs `codemix`, then writes the remaining Tamil in chat-style Latin letters:
  "தமிழ்" → "thamizh", "அது" → "adhu", "நன்றி" → "nandri".

## How it works

```mermaid
flowchart LR
    K["Right Option<br/>(Quartz event tap)"] -->|hold / release| R["Recorder<br/>16 kHz mono float32"]
    K -->|Right Option+M| M[["mode: tamil → english → tanglish → codemix"]]
    R -->|audio, in memory| T["Transcriber<br/>Whisper (mlx or hf)"]
    T -->|Tamil text| F["Formatter<br/>one class per mode"]
    M -.-> F
    F -->|text| I["Inserter<br/>clipboard + Cmd+V"]
    I --> A(["Text at your cursor"])
```

The pipeline is **Recorder → Transcriber → Formatter → Inserter**. Each stage sits behind an
interface, so backends and modes can be swapped from config and each stage can be tested alone.

| Stage | Contract | Code |
|---|---|---|
| Recorder | Records while the key is held; returns float32 mono audio at 16 kHz, with silence trimmed. | `src/pesu/recorder.py` |
| Transcriber | audio → (text, language, seconds). One class per backend. | `src/pesu/transcribers/` |
| Formatter | text → text for one mode. One class per mode. | `src/pesu/modes/` |
| Inserter | Pastes a string at the cursor. | `src/pesu/inserter.py` |

Design choices worth knowing:

- **Rules before models.** `tamil`, `codemix` and `tanglish` are word lists and ordered rules: instant,
  predictable and editable. Only `english` needs a language model.
- **Small, local models.** Whisper large-v3-turbo for speech and a 4-bit Sarvam-Translate for
  English, both on MLX. 4-bit was chosen over 8-bit for speed.
- **Numbers survive translation.** The translation model misreads Indian grouping (50,00,000 →
  50,000,000), so numbers go in as plain digits and come back regrouped Indian-style.
- **Paste, don't type.** Pesu inserts the whole result in one paste rather than simulating
  keystrokes. Cmd+V is sent with Command as its only modifier, so the Option key you're holding can't turn it
  into a different shortcut.
- **A raw key listener.** The hotkey uses a macOS Quartz event tap on raw key codes. That needs no
  extra dependency and avoids a known crash in keyboard-layout lookups on macOS 14+.
- **Three threads.** The key listener only queues events, a controller thread starts and stops the
  microphone, and one worker thread owns every model. The keyboard never waits on a model, and MLX
  stays on one thread.
- **Tanglish through ISO 15919.** Tamil goes to the ISO 15919 transliteration first, then through
  ordered rules to chat spelling (ḻ → zh, intervocalic த → dh). Only Tamil characters are
  transliterated, so English words and punctuation pass through untouched.

## Roadmap

The core pipeline and all four modes are done. These are the candidates for what comes next; none
is scheduled yet.

- [ ] **Menu-bar app.** Run without a terminal window, with permissions granted to Pesu itself
      rather than to your terminal.
- [ ] **Offline by default.** Turn off Hugging Face update checks once the models are downloaded.
- [ ] **Configurable hotkey.** Choose a key other than Right Option.
- [ ] **Accuracy scoring.** Reference transcripts for the eval clips, so `pesu eval` can report
      word error rates rather than side-by-side output.
- [ ] **Bigger loanword list** for `codemix`, including spellings fused with their endings
      (காருக்கு).
- [ ] **LLM-based codemix.** Needs a general instruction-following model; Sarvam-Translate always
      answers in full English.
- [ ] **Recorded demo GIFs** for each mode.

Ideas and votes are welcome in the issues.

## Contributing

Bug reports, Tamil spellings Pesu gets wrong, and pull requests are all welcome.

**The easiest contribution needs no Python.** If a loanword isn't converted, a filler isn't removed,
or a Tanglish spelling looks wrong, edit the TOML in `src/pesu/modes/data/` (see
[Customising without code](#customising-without-code)) and open a pull request with an example
sentence.

For code changes:

```sh
uv sync                                               # includes ruff and pytest
uv run ruff check . && uv run ruff format --check .   # must pass
uv run pytest                                         # must pass
```

- **Keep each pull request to one concern.** Small diffs, no unrelated refactors.
- **Add tests** in `tests/`. Tests must not need a microphone, the network or macOS permissions;
  use fakes for hardware and OS calls, as the existing tests do.
- **Keep it local.** Pesu doesn't call cloud APIs, and changes that send audio or text off the
  device won't be accepted.
- **Open an issue before adding a dependency**, saying what it is and why it's needed.
- **New speech backend:** add a file in `src/pesu/transcribers/` that subclasses `Transcriber`, and
  register it in `transcribers/__init__.py` and in `BACKENDS` in `config.py`.
- **New mode:** add a file in `src/pesu/modes/` that subclasses `Formatter`, and register it in
  `get_formatter` and `AVAILABLE` in `modes/__init__.py`. It then joins the Right Option+M cycle and
  `pesu eval`.
- Pesu is macOS-only by design, so please don't add cross-platform shims.

## Reference

### Configuration

Pesu reads `~/.config/pesu/config.toml`. The file is optional: a missing file or key uses the
default. Only top-level keys are read (no `[sections]`), and unknown keys are ignored.

| Key | Default | Meaning |
|---|---|---|
| `mode` | `"tamil"` | Starting mode: `tamil`, `english`, `tanglish` or `codemix`. |
| `hotkey` | `"right_option"` | The dictation key. Only `right_option` is supported. |
| `transcriber` | `"mlx"` | Speech-to-text backend: `mlx` (mlx-whisper) or `hf` (transformers on the GPU via MPS). |
| `mlx_model` | `"mlx-community/whisper-large-v3-turbo"` | Model for the `mlx` backend. |
| `hf_model` | `"vasista22/whisper-tamil-medium"` | Model for the `hf` backend. |
| `english_model` | `"mlx-community/sarvam-translate-mlx-4bit"` | mlx-lm model for `english` (and `codemix_llm`). |
| `codemix_llm` | `false` | Use the LLM instead of the word list for `codemix` (see Limitations). |
| `language` | `"ta"` | Language code passed to Whisper. |
| `sample_rate` | `16000` | Recording sample rate in Hz. Keep 16000; the models expect it. |
| `sounds` | `true` | Play the start and stop sounds. |

```toml
mode = "tanglish"
sounds = false
```

An unknown `mode`, `transcriber` or `hotkey` value is an error. `uv run pesu config` shows the
settings in effect.

### Commands

Commands that read config take `--config PATH` to use a different file.

| Command | What it does |
|---|---|
| `pesu listen [--mode M]` | The dictation daemon. |
| `pesu record [--seconds 5] [--out clip.wav] [--trim/--no-trim]` | Records from the mic and saves a 16 kHz mono WAV. |
| `pesu transcribe FILE [--backend mlx\|hf]` | Transcribes an audio file, with load and transcription times. |
| `pesu format TEXT [--mode M]` | Formats Tamil text in a mode, with load and format times. |
| `pesu paste TEXT [--delay 3] [--restore/--no-restore]` | Waits, then pastes into the focused app. |
| `pesu eval [--clips DIR] [--out FILE] [--llm/--no-llm]` | Runs a folder of WAV clips through every mode and writes a side-by-side markdown report. |
| `pesu config [--path FILE]` | Shows the effective config. |
| `pesu version` | Prints the version. |

To check each stage without the hotkey:

```sh
uv run pesu record --seconds 4 --out clip.wav     # say something in Tamil
uv run pesu transcribe clip.wav
uv run pesu format "<the text it printed>" --mode english
```

### Customising without code

The word lists and rules are TOML files in `src/pesu/modes/data/`. Edit one and restart
`pesu listen`.

| File | Controls |
|---|---|
| `tamil_fillers.toml` | Fillers removed anywhere or at the start of a sentence, and words whose doubling is kept. |
| `tamil_numbers.toml` | Number words: units, tens, and scales such as லட்சம் and கோடி. |
| `codemix_lexicon.toml` | English loanwords with every Tamil spelling Whisper produces for them, plus the endings kept with a hyphen. |
| `tanglish_rules.toml` | Ordered spelling rules from ISO 15919 to chat style (`ḻ` → `zh`, `ā` → `aa`, ...). |

### Limitations

- **macOS on Apple Silicon only.** No Windows or Linux support is planned.
- **Runs from a terminal.** You need a terminal window open while dictating, and permissions belong
  to the terminal.
- **Transcription quality is Whisper's.** Accuracy drops with noise and fast or dialect-heavy
  speech, and mistakes carry into every mode. The Tamil-specific `hf` model is an alternative, but
  slower.
- **The hotkey is fixed to Right Option.** Holding Right Option to type a special character starts,
  then cancels, a recording.
- **Codemix only knows its word list.** Loanwords spelled differently, or fused with their ending
  (காருக்கு), stay in Tamil script until you add that spelling.
- **`codemix_llm` doesn't work with Sarvam-Translate**, which always answers in full English. It
  stays off by default.
- **Tanglish spelling is one convention.** Chat Tamil has no standard spelling (pathu or pattu);
  edit `tanglish_rules.toml` to match yours.
- **Pasting borrows the clipboard for half a second.** An app that reads the clipboard slowly may
  paste the old content.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Nothing is pasted | Enable your terminal under Accessibility, then restart it. Check with `uv run pesu paste "test"`. If pasting fails, the text is left on the clipboard; press Cmd+V. |
| The hotkey does nothing | Enable your terminal under Input Monitoring and Accessibility, then restart it. |
| `Pesu needs ... permission` on start | As above; Pesu names the missing panes. |
| `[tamil] (no speech)` | The recording was under 0.3 s or too quiet. Hold the key a little longer and speak closer to the mic. |
| `error: can't record: ...` | Another app may be using the mic, or Microphone permission is off. |
| The first dictation or mode switch is slow | Models load on first use; later dictations take about a second. |
| `unknown mode ...` (or transcriber, hotkey) | Fix the value in `~/.config/pesu/config.toml`. |
| A setting in config.toml has no effect | Keys must be top level, not inside a `[section]`. Check with `uv run pesu config`. |
| Poor transcripts | Speak in a quiet room, or try `transcriber = "hf"`. |
| `uv: command not found` after installing uv | Open a new terminal, or run `source ~/.zshrc`. |
| Errors about the Hugging Face Hub with `HF_HUB_OFFLINE=1` | A model isn't downloaded yet. Run `./scripts/install.sh` once with the network on. |

## License

Pesu is released under the [MIT License](LICENSE). The models it downloads have their own
licenses; in particular, `mlx-community/sarvam-translate-mlx-4bit` is GPL-3.0.
