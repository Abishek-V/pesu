import pytest

from pesu.config import Config
from pesu.modes import get_formatter
from pesu.modes.tanglish import TanglishMode, to_tanglish

WORDS = [
    ("வணக்கம்", "vanakkam"),
    ("நான்", "naan"),
    ("தமிழ்", "thamizh"),
    ("அது", "adhu"),
    ("படம்", "padam"),
    ("பேசு", "pesu"),
    ("நன்றி", "nandri"),
    ("காற்று", "kaatru"),
    ("மஞ்சள்", "manjal"),
    ("பச்சை", "pachai"),
    ("தங்கம்", "thangam"),
    ("வந்து", "vandhu"),
    ("ரொம்ப", "romba"),
    ("சரி", "sari"),
    ("என்ன", "enna"),
    ("இல்லை", "illai"),
    ("நீ", "nee"),
    ("ஊர்", "oor"),
    ("மகன்", "magan"),
    ("வண்டி", "vandi"),
    ("பத்து", "pathu"),
]


@pytest.mark.parametrize(("tamil", "tanglish"), WORDS)
def test_words(tamil, tanglish):
    assert to_tanglish(tamil) == tanglish


def test_latin_digits_and_punctuation_untouched():
    assert to_tanglish("meeting-ல, 10 மணி. OK?") == "meeting-la, 10 mani. OK?"
    assert to_tanglish("") == ""


@pytest.mark.parametrize(
    ("spoken", "tanglish"),
    [
        ("நாளைக்கு மீட்டிங் இருக்கு", "naalaikku meeting irukku."),
        ("ம்ம் ஆபீஸ்ல பத்து மணிக்கு", "office-la 10 manikku."),
        ("கார்த்திக் வந்தான்", "kaarthik vandhaan."),
    ],
)
def test_tanglish_mode(spoken, tanglish):
    assert TanglishMode().format(spoken) == tanglish


def test_get_formatter_tanglish():
    assert isinstance(get_formatter("tanglish", Config()), TanglishMode)
