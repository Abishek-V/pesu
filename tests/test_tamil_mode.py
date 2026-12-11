import pytest

from pesu.modes import Formatter, format_text, get_formatter
from pesu.modes.numbers import (
    indian_group,
    parse_tamil_numbers,
    regroup_numbers,
    ungroup_numbers,
)
from pesu.modes.tamil import TamilMode

PAIRS = [
    # 1. filler anywhere, full stop
    ("ம்ம் நான் நாளைக்கு வருவேன்", "நான் நாளைக்கு வருவேன்."),
    # 2. multi-word sentence-start filler
    ("அது வந்து இன்னைக்கு மீட்டிங் இல்ல", "இன்னைக்கு மீட்டிங் இல்ல."),
    # 3. அப்புறம் removed only at the start of a sentence
    ("அப்புறம் நான் அப்புறம் பேசறேன்", "நான் அப்புறம் பேசறேன்."),
    # 4. filler at the start of the second sentence
    ("சரி. அது வந்து நாளைக்கு பார்க்கலாம்", "சரி. நாளைக்கு பார்க்கலாம்."),
    # 5. stutter collapsed
    ("நான் நான் வீட்டுக்கு போறேன்", "நான் வீட்டுக்கு போறேன்."),
    # 6. grammatical doubling kept
    ("மெல்ல மெல்ல நட", "மெல்ல மெல்ல நட."),
    # 7. whitespace, space before punctuation, no full stop after ?
    (
        "  வணக்கம்   எல்லாருக்கும் ,  எப்படி இருக்கீங்க ?  ",
        "வணக்கம் எல்லாருக்கும், எப்படி இருக்கீங்க?",
    ),
    # 8. number words -> lakh grouping
    ("இந்த வீடு ஐம்பது லட்சம் ரூபாய்", "இந்த வீடு 50,00,000 ரூபாய்."),
    # 9. fused 25 x scale word; Western commas regrouped Indian-style
    (
        "இருபத்தைந்து ஆயிரம் பேர், 1,250,000 ரூபாய் செலவு",
        "25,000 பேர், 12,50,000 ரூபாய் செலவு.",
    ),
    # 10. everything together
    (
        "ம்ம் அப்புறம் அந்த அந்த பில் ஆயிரத்து இருநூறு ரூபாய் ௨௫ பேருக்கு",
        "அந்த பில் 1200 ரூபாய் 25 பேருக்கு.",
    ),
]


@pytest.mark.parametrize(("before", "after"), PAIRS)
def test_pairs(before, after):
    assert get_formatter("tamil").format(before) == after


def test_get_formatter():
    f = get_formatter("tamil")
    assert isinstance(f, TamilMode) and isinstance(f, Formatter)
    assert f.name == "tamil"
    with pytest.raises(ValueError):
        get_formatter("bogus")


def test_format_text():
    assert format_text("ம்ம் அப்புறம் வணக்கம்", "tamil") == "வணக்கம்."


def test_empty():
    assert format_text("", "tamil") == ""
    assert format_text("   ", "tamil") == ""
    assert format_text("ம்ம்", "tamil") == ""


@pytest.mark.parametrize(
    ("n", "out"),
    [
        (5, "5"),
        (9999, "9999"),
        (10000, "10,000"),
        (1250000, "12,50,000"),
        (10000000, "1,00,00,000"),
    ],
)
def test_indian_group(n, out):
    assert indian_group(n) == out


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("ஒரு நாள்", "ஒரு நாள்"),
        ("ஐந்து புத்தகம்", "ஐந்து புத்தகம்"),
        ("ஐந்து ஆறு பேர்", "ஐந்து ஆறு பேர்"),
        ("ஒரு லட்சம்", "1,00,000"),
        ("இருபத்து ஐந்து பேர்", "25 பேர்"),
        ("தொண்ணூற்றொன்பது", "99"),
        ("பத்து", "10"),
        ("நூற்று இருபது", "120"),
        ("இரண்டாயிரத்து இருபத்து நான்கு", "2024"),
        ("ஐந்து லட்சத்து இருபது ஆயிரம்", "5,20,000"),
        ("இரண்டு கோடியே ஐம்பது லட்சம்", "2,50,00,000"),
        ("௧௨௩௪௫", "12,345"),
        ("9876543210", "9876543210"),
        ("01234567", "01234567"),
        ("ஆயிரம்,", "1000,"),
    ],
)
def test_numbers(before, after):
    assert parse_tamil_numbers(before) == after


def test_custom_fillers_file(tmp_path):
    path = tmp_path / "fillers.toml"
    path.write_text(
        'anywhere = ["அஅ"]\nsentence_start = ["சரி"]\nkeep_repeated = []\n', encoding="utf-8"
    )
    f = TamilMode(fillers_path=path)
    assert f.format("சரி அஅ நான் வந்தேன்") == "நான் வந்தேன்."
    assert f.format("ம்ம் மெல்ல மெல்ல") == "ம்ம் மெல்ல."


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("இந்த வீடு 50,00,000 ரூபாய்.", "இந்த வீடு 5000000 ரூபாய்."),
        ("1,25,00,000 and 12,500,000", "12500000 and 12500000"),
        ("25,000 பேர், 1200", "25000 பேர், 1200"),
        ("5,6 or 1, 2", "5,6 or 1, 2"),
    ],
)
def test_ungroup_numbers(before, after):
    assert ungroup_numbers(before) == after


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Rs. 5,000,000.", "Rs. 50,00,000."),
        ("12500000 rupees", "1,25,00,000 rupees"),
        ("25,000 people in 2024", "25,000 people in 2024"),
        ("1.25 crores, 1,200", "1.25 crores, 1200"),
        ("call 9876543210", "call 9876543210"),
    ],
)
def test_regroup_numbers(before, after):
    assert regroup_numbers(before) == after
