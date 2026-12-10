"""Hugging Face transformers backend (ASR pipeline on MPS)."""

from __future__ import annotations

import numpy as np

from pesu.transcribers.base import Transcriber

SAMPLE_RATE = 16_000


class HfTranscriber(Transcriber):
    name = "hf"
    default_model = "vasista22/whisper-tamil-medium"

    def _load(self) -> None:
        import torch
        from transformers import pipeline

        self._pipe = pipeline(
            "automatic-speech-recognition",
            model=self.model,
            device="mps",
            dtype=torch.float16,
        )
        _add_language_tokens(self._pipe.model.generation_config, self._pipe.tokenizer)

    def _transcribe(self, audio: np.ndarray) -> tuple[str, str]:
        out = self._pipe(
            {"raw": audio, "sampling_rate": SAMPLE_RATE},
            generate_kwargs={"language": self.language, "task": "transcribe"},
        )
        return out["text"], self.language


def _add_language_tokens(generation_config, tokenizer) -> None:
    """Fill in the language/task maps that `generate(language=...)` needs.

    Fine-tuned checkpoints saved with old transformers versions (such as
    vasista22/whisper-tamil-medium) ship a generation config without them.
    """
    if hasattr(generation_config, "lang_to_id") and hasattr(generation_config, "task_to_id"):
        return
    from transformers.models.whisper.tokenization_whisper import LANGUAGES

    unk = tokenizer.unk_token_id
    lang_to_id = {}
    for code in LANGUAGES:
        token = f"<|{code}|>"
        token_id = tokenizer.convert_tokens_to_ids(token)
        if token_id is not None and token_id != unk:
            lang_to_id[token] = token_id
    generation_config.lang_to_id = lang_to_id
    generation_config.task_to_id = {
        task: tokenizer.convert_tokens_to_ids(f"<|{task}|>") for task in ("transcribe", "translate")
    }
    generation_config.is_multilingual = True
    if getattr(generation_config, "no_timestamps_token_id", None) is None:
        generation_config.no_timestamps_token_id = tokenizer.convert_tokens_to_ids(
            "<|notimestamps|>"
        )
