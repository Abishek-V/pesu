"""`pesu listen`: hold Right Option to dictate, Right Option+M to switch mode.

Threads: the event tap runs on the main thread and only queues actions; a controller thread
turns them into recordings; one worker thread owns the models and does all loading and inference.
"""

from __future__ import annotations

import queue
import subprocess
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from pesu.config import Config
from pesu.hotkey import Action
from pesu.modes import AVAILABLE

START_SOUND = "Tink"
STOP_SOUND = "Pop"
READY = "Ready. Hold Right Option to dictate, Right Option+M to switch mode. Ctrl+C to quit."


def play_sound(name: str) -> None:
    """Play a macOS system sound without blocking."""
    subprocess.Popen(
        ["afplay", f"/System/Library/Sounds/{name}.aiff"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _silent(name: str) -> None:
    return None


class Dictation:
    """Turns hotkey actions into recordings and pipeline jobs. `handle` runs on one thread."""

    def __init__(
        self,
        recorder,
        pipeline,
        mode: str,
        submit: Callable[[Callable[[], None]], object],
        echo: Callable[[str], None] = print,
        sound: Callable[[str], None] = play_sound,
        modes: tuple[str, ...] = AVAILABLE,
    ) -> None:
        self.recorder = recorder
        self.pipeline = pipeline
        self.mode = mode
        self.submit = submit
        self.echo = echo
        self.sound = sound
        self.modes = modes

    @property
    def recording(self) -> bool:
        return self.recorder.recording

    def handle(self, action: Action) -> None:
        if action is Action.PRESS:
            self._start()
        elif action is Action.RELEASE:
            self._finish()
        elif action is Action.CYCLE:
            self.cancel()
            self.mode = self.modes[(self.modes.index(self.mode) + 1) % len(self.modes)]
            self.echo(f"mode: {self.mode}")
            mode = self.mode
            self.submit(lambda: self._warm(mode))
        elif action is Action.CHORD:
            self.cancel()  # Right Option was used to type a character, not to dictate

    def cancel(self) -> None:
        """Stop and discard any recording in progress, without a sound."""
        if self.recording:
            self.recorder.stop()

    def _start(self) -> None:
        if self.recording:
            return
        try:
            self.recorder.start()
        except Exception as e:
            self.echo(f"error: can't record: {e}")
            return
        self.sound(START_SOUND)

    def _finish(self) -> None:
        if not self.recording:
            return
        audio = self.recorder.stop()
        self.sound(STOP_SOUND)
        mode = self.mode
        self.submit(lambda: self._process(audio, mode))

    def _process(self, audio, mode: str) -> None:
        try:
            result = self.pipeline.run(audio, mode)
        except Exception as e:
            self.echo(f"error: {e}")
            return
        if result is None:
            self.echo(f"[{mode}] (no speech)")
        else:
            self.echo(
                f"[{mode}] {result.transcribe_seconds:.2f}s + {result.format_seconds:.2f}s  "
                f"{result.text}"
            )

    def _warm(self, mode: str) -> None:
        try:
            self.pipeline.warm(mode)
        except Exception as e:
            self.echo(f"error: can't load {mode}: {e}")


def run_listen(cfg: Config, mode: str, echo: Callable[[str], None] = print) -> None:
    """Run the dictation daemon until Ctrl+C. Raises PermissionError without OS permissions."""
    from pesu.hotkey import HotkeyTap, check_permissions
    from pesu.pipeline import Pipeline
    from pesu.recorder import Recorder

    check_permissions()
    pipeline = Pipeline.from_config(cfg)
    worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pesu-worker")
    dictation = Dictation(
        Recorder(cfg.sample_rate),
        pipeline,
        mode,
        submit=worker.submit,
        echo=echo,
        sound=play_sound if cfg.sounds else _silent,
    )

    def warm_up() -> None:
        echo(f"Loading models (mode: {mode})...")
        dictation._warm(mode)
        echo(READY)

    worker.submit(warm_up)

    actions: queue.Queue[Action] = queue.Queue()

    def control() -> None:
        while True:
            dictation.handle(actions.get())

    threading.Thread(target=control, name="pesu-controller", daemon=True).start()
    try:
        HotkeyTap(actions.put).run()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            dictation.cancel()
        except RuntimeError:  # the controller thread stopped it first
            pass
        worker.shutdown(wait=False, cancel_futures=True)
    echo("Stopped.")
