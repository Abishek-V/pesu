"""mlx-whisper backend (Apple Silicon, via MLX)."""

from __future__ import annotations

import numpy as np

from pesu.transcribers.base import Transcriber


class MlxTranscriber(Transcriber):
    name = "mlx"
    default_model = "mlx-community/whisper-large-v3-turbo"

    def _load(self) -> None:
        import mlx.core as mx
        from mlx_whisper.transcribe import ModelHolder

        # mlx_whisper.transcribe() loads lazily through ModelHolder and reuses what is
        # cached there, so loading here moves the cost out of the first transcription.
        ModelHolder.get_model(self.model, mx.float16)

    def _transcribe(self, audio: np.ndarray) -> tuple[str, str]:
        import mlx_whisper

        result = mlx_whisper.transcribe(audio, path_or_hf_repo=self.model, language=self.language)
        return result["text"], result.get("language") or self.language
