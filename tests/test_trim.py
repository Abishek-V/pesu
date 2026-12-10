import numpy as np

from pesu.recorder import SAMPLE_RATE, trim_silence


def _tone(seconds: float, amp: float = 0.5, freq: float = 440.0) -> np.ndarray:
    t = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def _noise(seconds: float, amp: float = 0.001) -> np.ndarray:
    rng = np.random.default_rng(0)
    return (amp * rng.standard_normal(int(SAMPLE_RATE * seconds))).astype(np.float32)


def test_trims_leading_and_trailing_silence():
    audio = np.concatenate([_noise(1.0), _tone(1.0), _noise(0.5)])
    out = trim_silence(audio, pad_ms=100)

    assert out.dtype == np.float32
    # 1 s of tone plus up to 100 ms padding each side, plus at most one frame of rounding.
    assert SAMPLE_RATE * 1.0 <= len(out) <= SAMPLE_RATE * (1.0 + 0.2 + 0.03)
    # The tone itself is kept intact.
    assert np.max(np.abs(out)) > 0.4


def test_all_silence_returns_empty():
    out = trim_silence(_noise(1.0))
    assert out.dtype == np.float32
    assert len(out) == 0


def test_empty_input():
    assert len(trim_silence(np.zeros(0, dtype=np.float32))) == 0
