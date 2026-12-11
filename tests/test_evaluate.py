import numpy as np
from typer.testing import CliRunner

from pesu.cli import app
from pesu.evaluate import ClipResult, ModeOutput, render_report, run_eval
from pesu.modes.base import Formatter
from pesu.transcribers.base import Transcriber


class FakeTranscriber(Transcriber):
    name = "fake"
    default_model = "fake"

    def __init__(self):
        super().__init__()
        self.calls = 0

    def _load(self):
        pass

    def _transcribe(self, audio):
        self.calls += 1
        return f"clip of {len(audio)}", "ta"


class Upper(Formatter):
    name = "upper"

    def __init__(self):
        self.calls = 0

    def format(self, text):
        self.calls += 1
        return text.upper()


def test_run_eval_transcribes_once_per_clip():
    transcriber, upper = FakeTranscriber(), Upper()
    clips = {"a.wav": np.zeros(3), "b.wav": np.zeros(5)}
    results = run_eval(clips, transcriber, {"upper": upper})
    assert transcriber.calls == 2 and upper.calls == 2
    assert [r.name for r in results] == ["a.wav", "b.wav"]
    assert results[1].transcript == "clip of 5"
    assert results[1].outputs[0].label == "upper" and results[1].outputs[0].text == "CLIP OF 5"


def test_render_report():
    results = [
        ClipResult("a.wav", "வணக்கம்", 0.5, [ModeOutput("tamil", "வணக்கம்.", 0.01)]),
        ClipResult("b.wav", "x", 0.4, [ModeOutput("tamil", "a | b", 0.03)]),
    ]
    report = render_report(results, {"transcriber": "mlx"})
    assert "- transcriber: `mlx`" in report
    assert "## a.wav" in report and "## b.wav" in report
    assert "| tamil | வணக்கம். | 0.01s |" in report
    assert "a \\| b" in report
    assert "| tamil | 0.02s |" in report
    assert render_report([], {}).startswith("# Pesu eval report")


def test_cli_eval_writes_report(tmp_path, monkeypatch):
    import soundfile as sf

    clips = tmp_path / "clips"
    clips.mkdir()
    sf.write(clips / "01.wav", np.zeros(1600, dtype=np.float32), 16_000)

    class FakePipeline:
        transcriber = FakeTranscriber()

    made = []

    def fake_get_formatter(mode, cfg=None):
        made.append((mode, cfg.codemix_llm))
        return Upper()

    monkeypatch.setattr("pesu.pipeline.Pipeline.from_config", lambda cfg: FakePipeline())
    monkeypatch.setattr("pesu.modes.get_formatter", fake_get_formatter)
    out = tmp_path / "out" / "report.md"
    args = ["eval", "--clips", str(clips), "--out", str(out)]
    result = CliRunner().invoke(app, [*args, "--config", str(tmp_path / "none.toml")])
    assert result.exit_code == 0, result.output
    report = out.read_text(encoding="utf-8")
    for label in ["tamil", "english", "tanglish", "codemix", "codemix (llm)"]:
        assert f"| {label} |" in report
    assert ("codemix", True) in made and ("codemix", False) in made

    made.clear()
    result = CliRunner().invoke(app, [*args, "--no-llm", "--config", str(tmp_path / "x.toml")])
    assert result.exit_code == 0 and ("codemix", True) not in made
