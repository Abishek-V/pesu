"""`tanglish` mode: Tamil in chat-style Latin spelling (vanakkam, thamizh, naalaikku).

English loanwords become English first (via the codemix lexicon), then each run of Tamil
characters goes Tamil -> ISO 15919 (indic-transliteration) -> chat spelling
(`data/tanglish_rules.toml`). Latin words, digits and punctuation are never touched.
"""

from __future__ import annotations

import re
import tomllib
import unicodedata
from functools import cache
from importlib.resources import files

from pesu.modes.base import Formatter

_TAMIL_RUN = re.compile(r"[஀-௿]+")
_ISO_VOWEL = "[aāiīuūeēoō]"


@cache
def _rules() -> list[tuple[re.Pattern[str], str]]:
    text = files("pesu.modes").joinpath("data/tanglish_rules.toml").read_text("utf-8")
    return [
        (re.compile(pattern.replace("{V}", _ISO_VOWEL)), repl)
        for pattern, repl in tomllib.loads(text)["rules"]
    ]


def _strip_marks(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def word_to_tanglish(tamil: str) -> str:
    """One run of Tamil characters -> chat-style Latin."""
    from indic_transliteration import sanscript

    # "tamil_superscripted" is plain Tamil to ISO (the "tamil" scheme guesses voiced consonants).
    text = sanscript.transliterate(tamil, "tamil_superscripted", sanscript.ISO)
    for pattern, repl in _rules():
        text = pattern.sub(repl, text)
    return _strip_marks(text)


def to_tanglish(text: str) -> str:
    """Transliterate every Tamil run in `text`; everything else is left as is."""
    return _TAMIL_RUN.sub(lambda m: word_to_tanglish(m.group()), text)


class TanglishMode(Formatter):
    name = "tanglish"

    def __init__(self, cleaner: Formatter | None = None) -> None:
        if cleaner is None:
            from pesu.modes.codemix import CodemixMode

            cleaner = CodemixMode()
        self.cleaner = cleaner

    def format(self, text: str) -> str:
        return to_tanglish(self.cleaner.format(text))
