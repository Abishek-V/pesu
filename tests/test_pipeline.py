import numpy as np

from pesu.config import Config
from pesu.modes.base import Formatter
from pesu.pipeline import Pipeline
from pesu.transcribers.base import Transcriber


class FakeTranscriber(Transcriber):
    name = "fake"
    default_model = "fake"

    def __init__(self, text="வணக்கம்"):
        super().__init__()
        self.text = text
        self.loads = 0
        self.audio = []

    def _load(self):
        self.loads += 1

    def _transcribe(self, audio):
        self.audio.append(audio)
        return self.text, "ta"


class FakeFormatter(Formatter):
    name = "fake"

    def __init__(self, mode):
        self.mode = mode
        self.loads = 0

    def load(self):
        self.loads += 1

    def format(self, text):
        return f"{self.mode}:{text}" if text else ""


class FakeInserter:
    def __init__(self):
        self.inserted = []

    def insert(self, text):
        self.inserted.append(text)


def speech(seconds=1.0):
    t = np.arange(int(16_000 * seconds)) / 16_000
    return (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def make(text="வணக்கம்"):
    made = []

    def make_formatter(mode):
        f = FakeFormatter(mode)
        made.append(f)
        return f

    transcriber, inserter = FakeTranscriber(text), FakeInserter()
    return Pipeline(transcriber, make_formatter, inserter), transcriber, inserter, made


def test_run_transcribes_formats_and_pastes():
    pipeline, transcriber, inserter, _ = make()
    silence = np.zeros(8000, dtype=np.float32)
    audio = np.concatenate([silence, speech(), silence])
    result = pipeline.run(audio, "tamil")
    assert result.text == "tamil:வணக்கம்" and result.mode == "tamil"
    assert result.transcribe_seconds >= 0 and result.format_seconds >= 0
    assert inserter.inserted == ["tamil:வணக்கம்"]
    # silence was trimmed before transcription
    assert 16_000 <= len(transcriber.audio[0]) < len(audio)


def test_silence_and_short_taps_touch_no_stage():
    pipeline, transcriber, inserter, made = make()
    assert pipeline.run(np.zeros(16_000, dtype=np.float32), "tamil") is None
    assert pipeline.run(speech(0.1), "tamil") is None
    assert pipeline.run(np.zeros(0, dtype=np.float32), "tamil") is None
    assert transcriber.audio == [] and inserter.inserted == [] and made == []


def test_empty_text_is_not_pasted():
    pipeline, _, inserter, _ = make(text="")
    result = pipeline.run(speech(), "tamil")
    assert result.text == "" and inserter.inserted == []


def test_formatters_cached_per_mode_and_warm_loads_both():
    pipeline, transcriber, _, made = make()
    pipeline.warm("tamil")
    pipeline.warm("tamil")
    pipeline.run(speech(), "tamil")
    pipeline.run(speech(), "english")
    assert [f.mode for f in made] == ["tamil", "english"]
    assert made[0].loads == 2 and transcriber.loads == 1


def test_from_config_picks_backend_model(monkeypatch):
    built = {}

    def fake_get_transcriber(name, model=None, language="ta"):
        built.update(name=name, model=model, language=language)
        return FakeTranscriber()

    monkeypatch.setattr("pesu.transcribers.get_transcriber", fake_get_transcriber)
    pipeline = Pipeline.from_config(Config(transcriber="hf", hf_model="x/hf"))
    assert built == {"name": "hf", "model": "x/hf", "language": "ta"}
    assert pipeline.formatter("tamil").name == "tamil"
    Pipeline.from_config(Config(mlx_model="x/mlx"))
    assert built["model"] == "x/mlx"
