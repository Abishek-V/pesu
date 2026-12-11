import tomllib
from importlib.resources import files

import pytest

from pesu.config import Config
from pesu.modes import get_formatter
from pesu.modes.codemix import (
    CODEMIX_SYSTEM_PROMPT,
    CODEMIX_TARGET,
    CodemixLlmMode,
    CodemixMode,
    Lexicon,
)
from pesu.modes.english import SYSTEM_PROMPT


@pytest.mark.parametrize(
    ("spoken", "codemix"),
    [
        ("நாளைக்கு மீட்டிங் இருக்கு", "நாளைக்கு meeting இருக்கு."),
        ("ம்ம் ஆபீஸ்ல பத்து மணிக்கு", "office-ல 10 மணிக்கு."),
        ("எனக்கு ஒரு காபி வேணும்", "எனக்கு ஒரு coffee வேணும்."),
        ("போன் பண்ணு, டைம் ஆச்சு", "phone பண்ணு, time ஆச்சு."),
        ("கார்த்திக் கார்ல வந்தான்", "கார்த்திக் car-ல வந்தான்."),
        ("எல்லாம் சரி", "எல்லாம் சரி."),
    ],
)
def test_codemix_mode(spoken, codemix):
    assert CodemixMode().format(spoken) == codemix


def test_lookup_needs_a_listed_suffix(tmp_path):
    path = tmp_path / "lexicon.toml"
    path.write_text('suffixes = ["ல"]\n[words]\ncar = ["கார்"]\n', encoding="utf-8")
    lexicon = Lexicon(path)
    assert lexicon.lookup("கார்") == "car"
    assert lexicon.lookup("கார்ல") == "car-ல"
    assert lexicon.lookup("கார்த்திக்") is None
    assert lexicon.replace("கார்? சரி.") == "car? சரி."


def test_shipped_lexicon_is_big_and_unambiguous():
    text = files("pesu.modes").joinpath("data/codemix_lexicon.toml").read_text("utf-8")
    words = tomllib.loads(text)["words"]
    assert len(words) >= 200
    spellings = [ta for tas in words.values() for ta in tas]
    assert len(spellings) == len(set(spellings))
    assert all(en == en.strip() and en.isascii() for en in words)


def test_llm_mode_uses_its_own_target(fake_mlx_lm):
    fake_mlx_lm.reply.text = "Output: நாளைக்கு meeting இருக்கு."
    f = CodemixLlmMode(model="some/model")
    assert f.name == "codemix"
    assert f.format("நாளைக்கு மீட்டிங் இருக்கு") == "நாளைக்கு meeting இருக்கு."
    f.format("வணக்கம்")
    system = fake_mlx_lm.messages[0][0]
    assert system == {"role": "system", "content": CODEMIX_SYSTEM_PROMPT}
    # The Sarvam template keeps only what follows the last ": " as the target language.
    assert CODEMIX_SYSTEM_PROMPT.split(": ")[-1] == CODEMIX_TARGET
    assert CODEMIX_SYSTEM_PROMPT != SYSTEM_PROMPT
    assert fake_mlx_lm.loads == ["some/model"]


def test_get_formatter_codemix_flag():
    assert type(get_formatter("codemix", Config())) is CodemixMode
    llm = get_formatter("codemix", Config(codemix_llm=True, english_model="x/y"))
    assert type(llm) is CodemixLlmMode and llm.model == "x/y"
