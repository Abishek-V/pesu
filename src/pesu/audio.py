"""Read audio files into the pipeline format: float32, mono, 16 kHz."""

from __future__ import annotations

from pathlib import Path

import numpy as np

SAMPLE_RATE = 16_000


def load_audio(path: str | Path, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Read an audio file, downmix to mono and resample (linear) to `sample_rate`."""
    import soundfile as sf

    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    audio = data.mean(axis=1)
    if sr != sample_rate and len(audio):
        n_out = round(len(audio) * sample_rate / sr)
        t_in = np.arange(len(audio)) / sr
        t_out = np.arange(n_out) / sample_rate
        audio = np.interp(t_out, t_in, audio)
    return audio.astype(np.float32, copy=False)
