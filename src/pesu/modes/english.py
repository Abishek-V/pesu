"""`english` mode: clean the Tamil, translate it with a local instruct model (mlx-lm)."""

from __future__ import annotations

import re

from pesu.config import Config
from pesu.modes.base import Formatter
from pesu.modes.numbers import regroup_numbers, ungroup_numbers

# Must end with "Target language: English": the Sarvam-Translate MLX chat template keeps only
# the text after the last ": " as the target language and renders its own trained prompt.
# Other models see the full instructions.
SYSTEM_PROMPT = (
    "Translate the text below to English. Use natural, fluent English. "
    "Keep names and numbers exactly as written. "
    "Output only the translation, with no explanations, notes, labels or quotes. "
    "Target language: English"
)
_GEMMA_END_OF_TURN = "<end_of_turn>"
_GEMMA_MODEL_TURN = "<start_of_turn>model\n"

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE = re.compile(r"```[\w-]*")
_LABEL = re.compile(r"^\s*(?:english(?:\s+translation)?|translation)\s*:\s*", re.I | re.M)
_LEADING = re.compile(
    r"^(?:"
    r"(?:sure|okay|ok|certainly|of course)\b[!,.]?\s*(?=here|translation|english|[\"“'‘«])"
    r"|here(?:'s|’s|\s+is)\b[^:\n]*?\btranslation\b[^:\n]*:\s*"
    r"|(?:output|answer)\s*:\s*"
    r")",
    re.IGNORECASE,
)
_NOTES = re.compile(
    r"\n\s*\(?\s*(?:notes?|explanation|translation notes?)\b.*"
    r"|\s*\((?:notes?|explanation)\b[^)]*\)\s*$",
    re.DOTALL | re.IGNORECASE,
)
_WRAPPERS = [('"', '"'), ("“", "”"), ("'", "'"), ("‘", "’"), ("«", "»"), ("`", "`"), ("**", "**")]


def _unwrap(text: str) -> str:
    for left, right in _WRAPPERS:
        inner = text[len(left) : -len(right)]
        if (
            len(text) > len(left) + len(right)
            and text.startswith(left)
            and text.endswith(right)
            and left not in inner
            and right not in inner
        ):
            return inner.strip()
    return text


def _with_generation_cue(prompt: str) -> str:
    """Open the model's turn if the chat template didn't (the Sarvam MLX template doesn't)."""
    if prompt.rstrip().endswith(_GEMMA_END_OF_TURN):
        return prompt.rstrip() + "\n" + _GEMMA_MODEL_TURN
    return prompt


def clean_translation(text: str) -> str:
    """Strip what a model adds around a translation: preambles, labels, notes, quotes."""
    previous = None
    while text != previous:
        previous = text
        text = _FENCE.sub("", _THINK.sub("", text))
        labels = list(_LABEL.finditer(text))
        if labels:
            text = text[labels[-1].end() :]
        text = _NOTES.sub("", text).strip()
        text = _LEADING.sub("", text)
        text = _unwrap(text)
    return " ".join(text.split())


class EnglishMode(Formatter):
    name = "english"
    system_prompt = SYSTEM_PROMPT

    def __init__(self, model: str | None = None, cleaner: Formatter | None = None) -> None:
        if cleaner is None:
            from pesu.modes.tamil import TamilMode

            cleaner = TamilMode()
        self.model = model or Config().english_model
        self.cleaner = cleaner
        self._model = None
        self._tokenizer = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if not self.loaded:
            import mlx_lm

            self._model, self._tokenizer = mlx_lm.load(self.model)

    def format(self, text: str) -> str:
        # The model misreads Indian grouping (50,00,000 -> 50,000,000) but keeps plain digits
        # exactly, so send plain digits and re-group its answer Indian-style.
        tamil = ungroup_numbers(self.cleaner.format(text))
        if not tamil:
            return ""
        self.load()

        import mlx_lm
        from mlx_lm.sample_utils import make_sampler

        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": tamil},
        ]
        prompt = _with_generation_cue(
            self._tokenizer.apply_chat_template(
                messages, add_generation_prompt=True, tokenize=False
            )
        )
        output = mlx_lm.generate(
            self._model,
            self._tokenizer,
            prompt,
            verbose=False,
            max_tokens=min(512, 32 + 4 * len(tamil.split())),
            sampler=make_sampler(temp=0.0),
        )
        return regroup_numbers(clean_translation(output))
