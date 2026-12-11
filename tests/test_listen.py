import types

import numpy as np
import pytest
from typer.testing import CliRunner

from pesu.cli import app
from pesu.hotkey import Action
from pesu.listen import START_SOUND, STOP_SOUND, Dictation
from pesu.pipeline import Result

PRESS, RELEASE, CYCLE, CHORD = Action.PRESS, Action.RELEASE, Action.CYCLE, Action.CHORD


class FakeRecorder:
    def __init__(self, fail=False):
        self.recording = False
        self.starts = 0
        self.fail = fail

    def start(self):
        if self.fail:
            raise RuntimeError("mic busy")
        self.recording = True
        self.starts += 1

    def stop(self):
        assert self.recording
        self.recording = False
        return np.ones(4, dtype=np.float32)


class FakePipeline:
    def __init__(self, error=None):
        self.runs = []
        self.warmed = []
        self.error = error

    def run(self, audio, mode):
        if self.error:
            raise self.error
        self.runs.append(mode)
        return Result(f"text in {mode}", mode, 0.5, 0.01)

    def warm(self, mode):
        self.warmed.append(mode)


def make(immediate=True, pipeline=None, recorder=None, sound=True):
    out = types.SimpleNamespace(echoed=[], sounds=[], jobs=[])
    out.recorder = recorder or FakeRecorder()
    out.pipeline = pipeline or FakePipeline()

    def submit(job):
        if immediate:
            job()
        else:
            out.jobs.append(job)

    out.d = Dictation(
        out.recorder,
        out.pipeline,
        "tamil",
        submit=submit,
        echo=out.echoed.append,
        sound=out.sounds.append if sound else (lambda name: None),
    )
    return out


def feed(d, *actions):
    for action in actions:
        d.handle(action)


def test_press_release_records_and_runs_pipeline():
    t = make()
    feed(t.d, PRESS, RELEASE)
    assert t.recorder.starts == 1 and not t.recorder.recording
    assert t.sounds == [START_SOUND, STOP_SOUND]
    assert t.pipeline.runs == ["tamil"]
    assert t.echoed == ["[tamil] 0.50s + 0.01s  text in tamil"]


def test_cycle_discards_clip_switches_mode_and_warms():
    t = make()
    feed(t.d, PRESS, CYCLE, RELEASE)
    assert t.pipeline.runs == []
    assert t.sounds == [START_SOUND]
    assert t.d.mode == "english" and t.echoed == ["mode: english"]
    assert t.pipeline.warmed == ["english"]
    for mode in ["tanglish", "codemix", "tamil"]:
        feed(t.d, PRESS, CYCLE, RELEASE)
        assert t.d.mode == mode and t.echoed[-1] == f"mode: {mode}"
    assert t.pipeline.runs == []


def test_chord_discards_clip():
    t = make()
    feed(t.d, PRESS, CHORD, RELEASE)
    assert t.pipeline.runs == [] and not t.recorder.recording
    assert t.d.mode == "tamil"


def test_stray_release_and_double_press():
    t = make()
    feed(t.d, RELEASE)
    assert t.pipeline.runs == [] and t.sounds == []
    feed(t.d, PRESS, PRESS, RELEASE)
    assert t.recorder.starts == 1 and t.pipeline.runs == ["tamil"]


def test_mode_is_captured_at_release():
    t = make(immediate=False)
    feed(t.d, PRESS, RELEASE, PRESS, CYCLE, RELEASE)
    assert t.d.mode == "english"
    for job in t.jobs:
        job()
    assert t.pipeline.runs == ["tamil"]


def test_pipeline_error_is_echoed_not_raised():
    t = make(pipeline=FakePipeline(error=RuntimeError("model broke")))
    feed(t.d, PRESS, RELEASE)
    assert t.echoed == ["error: model broke"]


def test_no_speech_is_reported():
    t = make()
    t.pipeline.run = lambda audio, mode: None
    feed(t.d, PRESS, RELEASE)
    assert t.echoed == ["[tamil] (no speech)"]


def test_recorder_failure_is_echoed():
    t = make(recorder=FakeRecorder(fail=True))
    feed(t.d, PRESS, RELEASE)
    assert t.echoed == ["error: can't record: mic busy"]
    assert t.sounds == [] and t.pipeline.runs == []


def test_sounds_off():
    t = make(sound=False)
    feed(t.d, PRESS, RELEASE)
    assert t.sounds == [] and t.pipeline.runs == ["tamil"]


@pytest.fixture
def fake_run_listen(monkeypatch):
    calls = types.SimpleNamespace(args=[], error=None)

    def run_listen(cfg, mode, echo=print):
        calls.args.append((cfg, mode))
        if calls.error:
            raise calls.error

    monkeypatch.setattr("pesu.listen.run_listen", run_listen)
    return calls


def test_cli_listen(fake_run_listen, tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text('mode = "english"\n')
    result = CliRunner().invoke(app, ["listen", "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    assert fake_run_listen.args[0][1] == "english"

    result = CliRunner().invoke(app, ["listen", "--mode", "tamil", "--config", str(cfg)])
    assert fake_run_listen.args[1][1] == "tamil"


def test_cli_listen_errors(fake_run_listen, tmp_path):
    none = str(tmp_path / "none.toml")
    result = CliRunner().invoke(app, ["listen", "--mode", "bogus", "--config", none])
    assert result.exit_code == 2 and fake_run_listen.args == []

    fake_run_listen.error = PermissionError("needs Accessibility")
    result = CliRunner().invoke(app, ["listen", "--config", none])
    assert result.exit_code == 1
    assert "Accessibility" in result.output
