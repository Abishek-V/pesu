"""Spoken Tamil numbers -> digits, and Indian-style digit grouping (12,50,000)."""

from __future__ import annotations

import math
import re
import tomllib
from functools import cache
from importlib.resources import files

# Independent vowel -> the vowel sign it becomes after a consonant (அ is inherent).
_VOWEL_SIGNS = {
    "அ": "",
    "ஆ": "ா",
    "இ": "ி",
    "ஈ": "ீ",
    "உ": "ு",
    "ஊ": "ூ",
    "எ": "ெ",
    "ஏ": "ே",
    "ஐ": "ை",
    "ஒ": "ொ",
    "ஓ": "ோ",
    "ஔ": "ௌ",
}
_STEM_ENDINGS = ("ு", "ி")
_TAMIL_DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")
_TRAILING_PUNCT = ",.?!;:"
_DIGIT_RUN = re.compile(r"\d[\d,]*\d|\d")
_GROUPED = re.compile(r"\d{1,3}(,\d{2,3})*,\d{3}")


def indian_group(n: int) -> str:
    """Format `n` with Indian grouping (12,50,000). Numbers below 10,000 are left plain."""
    s = str(n)
    if n < 10_000:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    groups.insert(0, head)
    return ",".join([*groups, tail])


def _fuse(stem: str, unit: str) -> str:
    """Join a tens stem and a unit word the way Tamil writes them (இருபத்து + ஐந்து)."""
    sign = _VOWEL_SIGNS.get(unit[0])
    if sign is None:
        return stem + unit
    base = stem[:-1] if stem.endswith(_STEM_ENDINGS) else stem
    return base + sign + unit[1:]


@cache
def _lexicon() -> dict[str, tuple[str, int]]:
    """Map each number word to (kind, value)."""
    text = files("pesu.modes").joinpath("data/tamil_numbers.toml").read_text(encoding="utf-8")
    data = tomllib.loads(text)
    kinds = {
        "units": "unit",
        "articles": "article",
        "tens": "tens",
        "tens_prefix": "prefix",
        "hundreds": "hundred",
        "thousands": "thousand",
        "scales": "scale",
    }
    lex: dict[str, tuple[str, int]] = {}
    for table, kind in kinds.items():
        for word, value in data.get(table, {}).items():
            lex[word] = (kind, value)
    for stem, tens in data.get("tens_prefix", {}).items():
        for unit, value in data.get("units", {}).items():
            lex.setdefault(_fuse(stem, unit), ("tens", tens + value))
    return lex


def _split_punct(token: str) -> tuple[str, str]:
    core = token.rstrip(_TRAILING_PUNCT)
    return core, token[len(core) :]


def _parse_phrase(tokens: list[str], i: int) -> tuple[int, int, str] | None:
    """Parse a number phrase starting at tokens[i].

    Returns (value, next index, trailing punctuation of the last token), or None.
    Within each block below 1000 the order is [hundred] [prefix unit | tens | unit];
    a scale word closes the block, and scales must get smaller (லட்சத்து ... ஆயிரம்).
    """
    lex = _lexicon()
    total, block, last_scale = 0, 0, math.inf
    state = "empty"  # empty | article | hundred | prefix | done
    j, trail = i, ""
    while j < len(tokens):
        core, punct = _split_punct(tokens[j])
        kind, value = lex.get(core, (None, 0))
        if kind == "article" and j == i:
            block, state = value, "article"
        elif kind == "hundred" and state in ("empty", "article"):
            block, state = value, "hundred"
        elif kind == "prefix" and state in ("empty", "hundred"):
            block, state = block + value, "prefix"
        elif kind == "tens" and state in ("empty", "hundred"):
            block, state = block + value, "done"
        elif kind == "unit" and state in ("empty", "hundred", "prefix"):
            block, state = block + value, "done"
        elif kind == "thousand" and state == "empty" and value < last_scale:
            total, last_scale = total + value, 1000
        elif kind == "scale" and state != "prefix" and value < last_scale:
            total, block, last_scale, state = total + (block or 1) * value, 0, value, "empty"
        else:
            break
        j, trail = j + 1, punct
        if punct:
            break
    if state == "article":  # a bare ஒரு is the article "a", not a number
        return None
    if j == i:
        return None
    return total + block, j, trail


def _words_to_digits(text: str) -> str:
    tokens = text.split()
    out: list[str] = []
    i = 0
    while i < len(tokens):
        parsed = _parse_phrase(tokens, i)
        if parsed is None or parsed[0] < 10:  # lone single digits stay words
            out.append(tokens[i])
            i += 1
            continue
        value, i, trail = parsed
        out.append(indian_group(value) + trail)
    return " ".join(out)


def _regroup(match: re.Match[str]) -> str:
    run = match.group()
    if "," in run and not _GROUPED.fullmatch(run):
        return run  # commas that aren't digit grouping, e.g. "5,6"
    digits = run.replace(",", "")
    if digits.startswith("0") or len(digits) >= 10:  # phone numbers, codes
        return run
    return indian_group(int(digits))


def _ungroup(match: re.Match[str]) -> str:
    run = match.group()
    return run.replace(",", "") if _GROUPED.fullmatch(run) else run


def regroup_numbers(text: str) -> str:
    """Re-group comma-grouped or plain digit runs Indian-style (see `indian_group`)."""
    return _DIGIT_RUN.sub(_regroup, text)


def ungroup_numbers(text: str) -> str:
    """Drop grouping commas from numbers (50,00,000 -> 5000000); other commas stay."""
    return _DIGIT_RUN.sub(_ungroup, text)


def parse_tamil_numbers(text: str) -> str:
    """Turn spoken Tamil numbers and Tamil numerals into digits, grouped Indian-style."""
    return regroup_numbers(_words_to_digits(text.translate(_TAMIL_DIGITS)))
