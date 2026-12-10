import numpy as np
import soundfile as sf

from pesu.audio import load_audio


def test_stereo_44k_becomes_mono_16k(tmp_path):
    sr = 44_100
    t = np.arange(sr) / sr
    left = 0.5 * np.sin(2 * np.pi * 440 * t)
    stereo = np.stack([left, left], axis=1).astype(np.float32)
    path = tmp_path / "in.wav"
    sf.write(path, stereo, sr)

    audio = load_audio(path)
    assert audio.dtype == np.float32
    assert audio.ndim == 1
    assert len(audio) == 16_000
    assert 0.45 < np.max(np.abs(audio)) <= 0.51


def test_16k_mono_passes_through(tmp_path):
    data = np.linspace(-0.5, 0.5, 1600, dtype=np.float32)
    path = tmp_path / "in.wav"
    sf.write(path, data, 16_000, subtype="FLOAT")
    np.testing.assert_allclose(load_audio(path), data)
