"""`codemix` mode: Tamil script, with English loanwords written in English.

`CodemixMode` uses a lexicon (`data/codemix_lexicon.toml`). `CodemixLlmMode` asks the
translation model instead; `get_formatter` picks it when `codemix_llm` is set in config.
"""

from __future__ import annotations

import tomllib
from functools import cache
from importlib.resources import files
from pathlib import Path

from pesu.modes.base import Formatter
from pesu.modes.english import EnglishMode

_TRAILING_PUNCT = ",.?!;:"

# The Sarvam-Translate chat template keeps only the text after the last ": " and renders
# "Translate the text below to <that>.", so the instruction has to be the target language.
CODEMIX_TARGET = "Tamil in Tamil script, but with English loanwords written in English letters"
CODEMIX_SYSTEM_PROMPT = (
    "Rewrite the text below in Tamil script, writing English loanwords in English letters. "
    "Keep names and numbers exactly as written. Output only the result. "
    f"Target language: {CODEMIX_TARGET}"
)


@cache
def _default_lexicon_text() -> str:
    return files("pesu.modes").joinpath("data/codemix_lexicon.toml").read_text("utf-8")


class Lexicon:
    """Tamil-script spellings of English loanwords -> English."""

    def __init__(self, path: Path | None = None) -> None:
        text = _default_lexicon_text() if path is None else Path(path).read_text("utf-8")
        data = tomllib.loads(text)
        self.words = {ta: en for en, spellings in data["words"].items() for ta in spellings}
        # Longest suffix first, so "ல்ல" wins over "ல".
        self.suffixes = sorted(data.get("suffixes", []), key=len, reverse=True)

    def lookup(self, word: str) -> str | None:
        """English for `word`, keeping a known Tamil suffix as "meeting-ல"; None if unknown."""
        if word in self.words:
            return self.words[word]
        for suffix in self.suffixes:
            stem = word[: -len(suffix)]
            if word.endswith(suffix) and stem in self.words:
                return f"{self.words[stem]}-{suffix}"
        return None

    def replace(self, text: str) -> str:
        out = []
        for token in text.split():
            core = token.rstrip(_TRAILING_PUNCT)
            english = self.lookup(core)
            out.append(token if english is None else english + token[len(core) :])
        return " ".join(out)


class CodemixMode(Formatter):
    name = "codemix"

    def __init__(self, lexicon: Lexicon | None = None, cleaner: Formatter | None = None) -> None:
        if cleaner is None:
            from pesu.modes.tamil import TamilMode

            cleaner = TamilMode()
        self.lexicon = lexicon or Lexicon()
        self.cleaner = cleaner

    def format(self, text: str) -> str:
        return self.lexicon.replace(self.cleaner.format(text))


class CodemixLlmMode(EnglishMode):
    """Code-mix through the translation model (`english_model`), same pipeline as `english`."""

    name = "codemix"
    system_prompt = CODEMIX_SYSTEM_PROMPT
