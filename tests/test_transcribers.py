import sys
import types

import numpy as np
import pytest
import soundfile as sf
from typer.testing import CliRunner

from pesu.cli import app
from pesu.transcribers import Transcriber, Transcription, get_transcriber
from pesu.transcribers.hf import HfTranscriber, _add_language_tokens
from pesu.transcribers.mlx import MlxTranscriber

AUDIO = np.zeros(16_000, dtype=np.float32)


class FakeTranscriber(Transcriber):
    name = "fake"
    default_model = "fake/model"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loads = 0

    def _load(self):
        self.loads += 1

    def _transcribe(self, audio):
        return "  வணக்கம்  ", self.language


def test_loads_once_and_returns_tuple():
    t = FakeTranscriber()
    t.load()
    r1 = t.transcribe(AUDIO)
    r2 = t.transcribe(AUDIO)
    assert t.loads == 1
    assert isinstance(r1, Transcription) and isinstance(r1, tuple)
    text, language, seconds = r2
    assert text == "வணக்கம்"
    assert language == "ta"
    assert seconds >= 0


def test_transcribe_loads_lazily():
    t = FakeTranscriber()
    assert not t.loaded
    t.transcribe(AUDIO)
    assert t.loaded and t.loads == 1


def test_get_transcriber():
    mlx = get_transcriber("mlx")
    assert isinstance(mlx, MlxTranscriber)
    assert mlx.model == "mlx-community/whisper-large-v3-turbo"
    hf = get_transcriber("hf", language="ta")
    assert isinstance(hf, HfTranscriber)
    assert hf.model == "vasista22/whisper-tamil-medium"
    assert get_transcriber("hf", model="other/model").model == "other/model"
    with pytest.raises(ValueError):
        get_transcriber("bogus")


def _module(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    return mod


def test_mlx_backend(monkeypatch):
    loads, calls = [], []

    class ModelHolder:
        @classmethod
        def get_model(cls, path, dtype):
            loads.append((path, dtype))

    def fake_transcribe(audio, **kwargs):
        calls.append(kwargs)
        return {"text": " text ", "language": "ta"}

    mx = _module("mlx.core", float16="f16")
    monkeypatch.setitem(sys.modules, "mlx", _module("mlx", core=mx))
    monkeypatch.setitem(sys.modules, "mlx.core", mx)
    monkeypatch.setitem(
        sys.modules, "mlx_whisper", _module("mlx_whisper", transcribe=fake_transcribe)
    )
    monkeypatch.setitem(
        sys.modules,
        "mlx_whisper.transcribe",
        _module("mlx_whisper.transcribe", ModelHolder=ModelHolder),
    )

    t = MlxTranscriber()
    t.transcribe(AUDIO)
    result = t.transcribe(AUDIO)
    assert loads == [("mlx-community/whisper-large-v3-turbo", "f16")]
    assert calls[0] == {
        "path_or_hf_repo": "mlx-community/whisper-large-v3-turbo",
        "language": "ta",
    }
    assert result.text == "text"
    assert result.language == "ta"


def test_hf_backend(monkeypatch):
    built, calls = [], []

    def fake_pipeline(task, **kwargs):
        built.append((task, kwargs))

        class Pipe:
            model = types.SimpleNamespace(
                generation_config=types.SimpleNamespace(lang_to_id={}, task_to_id={})
            )
            tokenizer = None

            def __call__(self, inputs, **call_kwargs):
                calls.append((inputs, call_kwargs))
                return {"text": " text "}

        return Pipe()

    monkeypatch.setitem(sys.modules, "torch", _module("torch", float16="f16"))
    monkeypatch.setitem(
        sys.modules, "transformers", _module("transformers", pipeline=fake_pipeline)
    )

    t = HfTranscriber()
    t.transcribe(AUDIO)
    result = t.transcribe(AUDIO)
    assert len(built) == 1
    task, kwargs = built[0]
    assert task == "automatic-speech-recognition"
    assert kwargs == {"model": "vasista22/whisper-tamil-medium", "device": "mps", "dtype": "f16"}
    inputs, call_kwargs = calls[0]
    assert inputs["sampling_rate"] == 16_000
    assert call_kwargs["generate_kwargs"]["language"] == "ta"
    assert result == ("text", "ta", result.seconds)


def test_add_language_tokens_fills_old_generation_config():
    vocab = {"<|ta|>": 50287, "<|en|>": 50259, "<|transcribe|>": 50359, "<|translate|>": 50358}
    vocab["<|notimestamps|>"] = 50363
    tokenizer = types.SimpleNamespace(
        unk_token_id=50257, convert_tokens_to_ids=lambda tok: vocab.get(tok, 50257)
    )
    cfg = types.SimpleNamespace()
    _add_language_tokens(cfg, tokenizer)
    assert cfg.lang_to_id == {"<|en|>": 50259, "<|ta|>": 50287}
    assert cfg.task_to_id == {"transcribe": 50359, "translate": 50358}
    assert cfg.is_multilingual is True
    assert cfg.no_timestamps_token_id == 50363


@pytest.fixture
def fake_backend(monkeypatch):
    made = []

    def fake_get_transcriber(name, model=None, language="ta"):
        t = FakeTranscriber(model=model, language=language)
        made.append((name, model, t))
        return t

    monkeypatch.setattr("pesu.transcribers.get_transcriber", fake_get_transcriber)
    return made


@pytest.fixture
def wav(tmp_path):
    path = tmp_path / "clip.wav"
    sf.write(path, AUDIO, 16_000)
    return path


def test_cli_transcribe_default_backend_from_config(tmp_path, wav, fake_backend):
    cfg = tmp_path / "config.toml"
    cfg.write_text('transcriber = "hf"\n')
    result = CliRunner().invoke(app, ["transcribe", str(wav), "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    assert "வணக்கம்" in result.output
    assert "load:" in result.output and "transcribe:" in result.output
    name, model, t = fake_backend[0]
    assert (name, model) == ("hf", "vasista22/whisper-tamil-medium")
    assert t.loads == 1


def test_cli_transcribe_backend_option(tmp_path, wav, fake_backend):
    missing = tmp_path / "missing.toml"
    args = ["transcribe", str(wav), "--backend", "mlx", "--config", str(missing)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert fake_backend[0][:2] == ("mlx", "mlx-community/whisper-large-v3-turbo")


def test_cli_transcribe_bad_backend(tmp_path, wav, fake_backend):
    missing = tmp_path / "missing.toml"
    args = ["transcribe", str(wav), "--backend", "bogus", "--config", str(missing)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code != 0
    assert not fake_backend
