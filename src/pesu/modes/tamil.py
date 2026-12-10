"""`tamil` mode: rule-based cleanup of Tamil transcripts."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from pesu.modes.base import Formatter
from pesu.modes.numbers import parse_tamil_numbers

_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.?!;:])")
_TRAILING_PUNCT = ",.?!;:"
_SENTENCE_END = (".", "?", "!")


def _normalize(text: str) -> str:
    return _SPACE_BEFORE_PUNCT.sub(r"\1", " ".join(text.split()))


def _core(token: str) -> str:
    return token.rstrip(_TRAILING_PUNCT)


def _match(tokens: list[str], i: int, phrase: list[str]) -> bool:
    """True if `phrase` matches tokens[i:]; only its last word may carry punctuation."""
    end = i + len(phrase)
    if end > len(tokens):
        return False
    window = tokens[i:end]
    if any(_core(t) != t for t in window[:-1]):
        return False
    return [_core(t) for t in window] == phrase


def _drop(out: list[str], removed: str) -> None:
    """Keep sentence-ending punctuation of a removed token by moving it to the previous word."""
    punct = removed[len(_core(removed)) :].lstrip(",")
    if punct and out:
        out[-1] = _core(out[-1]) + punct


class TamilMode(Formatter):
    name = "tamil"

    def __init__(self, fillers_path: Path | None = None) -> None:
        if fillers_path is None:
            from importlib.resources import files

            text = files("pesu.modes").joinpath("data/tamil_fillers.toml").read_text("utf-8")
        else:
            text = Path(fillers_path).read_text(encoding="utf-8")
        data = tomllib.loads(text)
        self.anywhere = [f.split() for f in data.get("anywhere", [])]
        self.sentence_start = [f.split() for f in data.get("sentence_start", [])]
        self.keep_repeated = set(data.get("keep_repeated", []))

    def format(self, text: str) -> str:
        tokens = _normalize(text).split()
        tokens = self._remove_fillers(tokens)
        tokens = self._collapse_repeats(tokens)
        text = _normalize(parse_tamil_numbers(" ".join(tokens)))
        if not text:
            return ""
        if not text.endswith(_SENTENCE_END):
            text = text.rstrip(_TRAILING_PUNCT) + "."
        return text

    def _remove_fillers(self, tokens: list[str]) -> list[str]:
        out: list[str] = []
        at_start = True
        i = 0
        while i < len(tokens):
            fillers = self.anywhere + (self.sentence_start if at_start else [])
            phrase = next((f for f in fillers if f and _match(tokens, i, f)), None)
            if phrase:
                i += len(phrase)
                _drop(out, tokens[i - 1])
                continue
            out.append(tokens[i])
            at_start = tokens[i].endswith(_SENTENCE_END)
            i += 1
        return out

    def _collapse_repeats(self, tokens: list[str]) -> list[str]:
        out: list[str] = []
        for tok in tokens:
            prev = out[-1] if out else None
            if (
                prev is not None
                and prev == _core(prev)
                and _core(tok) == prev
                and prev not in self.keep_repeated
            ):
                out[-1] = tok  # keep the later copy, with its punctuation
                continue
            out.append(tok)
        return out
