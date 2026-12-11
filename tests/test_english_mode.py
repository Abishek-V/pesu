import sys
import types

import pytest
from typer.testing import CliRunner

from pesu.cli import app
from pesu.config import Config, load_config
from pesu.modes import Formatter, format_text, get_formatter
from pesu.modes.english import SYSTEM_PROMPT, EnglishMode, clean_translation

CLEAN = [
    # preamble + wrapping quotes
    ('Here is the translation:\n"Send the report to Priya."', "Send the report to Priya."),
    # chatter + label + curly quotes
    ("Sure! Translation: “I want a coffee.”", "I want a coffee."),
    ("Here's the English translation of the text: I am coming.", "I am coming."),
    # trailing note
    (
        'Rajesh came from Chennai yesterday.\n\nNote: "நேத்து" is colloquial.',
        "Rajesh came from Chennai yesterday.",
    ),
    ("Meeting at 10.\n(Note: 'மணி' means o'clock.)", "Meeting at 10."),
    # reasoning block
    ("<think>The user wants English.</think>\nMeeting at 10.", "Meeting at 10."),
    # source echoed first
    ("Tamil: நான் வருவேன்.\nEnglish: I will come.", "I will come."),
    # code fence and bold
    ("```\nThis house costs 50,00,000 rupees.\n```", "This house costs 50,00,000 rupees."),
    ("**I want a coffee, without sugar.**", "I want a coffee, without sugar."),
    # already clean, and internal quotes kept
    ("There's a meeting tomorrow at 10.", "There's a meeting tomorrow at 10."),
    ('He said "yes" to Rajesh.', 'He said "yes" to Rajesh.'),
    ("  Okay,   'Good   morning.'  ", "Good morning."),
    # "Okay" that is part of the translation stays
    ("Okay, I'll come tomorrow.", "Okay, I'll come tomorrow."),
    ("", ""),
]


@pytest.mark.parametrize(("raw", "clean"), CLEAN)
def test_clean_translation(raw, clean):
    assert clean_translation(raw) == clean


@pytest.fixture
def fake_mlx_lm(monkeypatch):
    calls = types.SimpleNamespace(loads=[], prompts=[], kwargs=[], samplers=[], messages=[])
    reply = types.SimpleNamespace(text='Here is the translation: "This house costs 50,00,000."')

    class Tokenizer:
        def apply_chat_template(self, messages, add_generation_prompt, tokenize=True):
            assert add_generation_prompt and not tokenize
            calls.messages.append(messages)
            return "PROMPT:" + messages[-1]["content"]

    def load(path):
        calls.loads.append(path)
        return "model", Tokenizer()

    def generate(model, tokenizer, prompt, verbose=False, **kwargs):
        calls.prompts.append(prompt)
        calls.kwargs.append(kwargs)
        return reply.text

    def make_sampler(temp=0.0, **kwargs):
        calls.samplers.append(temp)
        return "sampler"

    mod = types.ModuleType("mlx_lm")
    mod.load, mod.generate = load, generate
    sample_utils = types.ModuleType("mlx_lm.sample_utils")
    sample_utils.make_sampler = make_sampler
    monkeypatch.setitem(sys.modules, "mlx_lm", mod)
    monkeypatch.setitem(sys.modules, "mlx_lm.sample_utils", sample_utils)
    calls.reply = reply
    return calls


def test_english_mode_translates_cleaned_text(fake_mlx_lm):
    f = EnglishMode(model="some/model")
    out1 = f.format("ம்ம் இந்த வீடு ஐம்பது லட்சம் ரூபாய்")
    out2 = f.format("அப்புறம் வணக்கம்")
    assert out1 == "This house costs 50,00,000."
    assert out2 == out1
    assert fake_mlx_lm.loads == ["some/model"]
    assert fake_mlx_lm.samplers and set(fake_mlx_lm.samplers) == {0.0}
    system, user = fake_mlx_lm.messages[0]
    assert system == {"role": "system", "content": SYSTEM_PROMPT}
    assert user == {"role": "user", "content": "இந்த வீடு 50,00,000 ரூபாய்."}
    assert fake_mlx_lm.messages[1][1]["content"] == "வணக்கம்."
    kwargs = fake_mlx_lm.kwargs[0]
    assert kwargs["sampler"] == "sampler"
    assert 0 < kwargs["max_tokens"] <= 512


def test_system_prompt_names_target_language_last():
    # The Sarvam-Translate MLX chat template reads the target language from the text after
    # the last ": " in the system message and drops the rest.
    assert SYSTEM_PROMPT.split(": ")[-1] == "English"


def test_gemma_prompt_without_generation_cue_gets_one(fake_mlx_lm, monkeypatch):
    from pesu.modes import english

    f = EnglishMode(model="some/model")
    f.load()
    monkeypatch.setattr(
        f._tokenizer,
        "apply_chat_template",
        lambda messages, add_generation_prompt, tokenize: "<start_of_turn>user\nx<end_of_turn>",
        raising=False,
    )
    f.format("வணக்கம்")
    assert fake_mlx_lm.prompts[-1] == "<start_of_turn>user\nx<end_of_turn>\n<start_of_turn>model\n"
    assert english._with_generation_cue("plain prompt") == "plain prompt"


def test_english_mode_empty_input_skips_model(fake_mlx_lm):
    f = EnglishMode(model="some/model")
    assert f.format("") == ""
    assert f.format("ம்ம்") == ""
    assert not f.loaded
    assert fake_mlx_lm.loads == []


def test_english_mode_load_is_explicit_and_once(fake_mlx_lm):
    f = EnglishMode(model="some/model")
    f.load()
    f.load()
    assert f.loaded and fake_mlx_lm.loads == ["some/model"]


def test_get_formatter_english_uses_config():
    f = get_formatter("english", Config(english_model="my/model"))
    assert isinstance(f, EnglishMode) and isinstance(f, Formatter)
    assert f.model == "my/model"
    assert get_formatter("english").model == Config().english_model
    with pytest.raises(ValueError):
        get_formatter("bogus")


def test_format_text_english(fake_mlx_lm):
    out = format_text("வணக்கம்", "english", Config(english_model="x/y"))
    assert out == "This house costs 50,00,000."
    assert fake_mlx_lm.loads == ["x/y"]


def test_config_english_model(tmp_path):
    assert load_config(tmp_path / "missing.toml").english_model == (
        "mlx-community/sarvam-translate-mlx-4bit"
    )
    path = tmp_path / "config.toml"
    path.write_text('english_model = "other/model"\n')
    assert load_config(path).english_model == "other/model"


def test_cli_format(tmp_path, monkeypatch):
    made = []

    class FakeFormatter(Formatter):
        name = "fake"

        def __init__(self):
            self.loads = 0

        def load(self):
            self.loads += 1

        def format(self, text):
            return f"<{text}>"

    def fake_get_formatter(mode, cfg=None):
        f = FakeFormatter()
        made.append((mode, cfg, f))
        return f

    monkeypatch.setattr("pesu.modes.get_formatter", fake_get_formatter)
    cfg = tmp_path / "config.toml"
    cfg.write_text('mode = "english"\n')
    result = CliRunner().invoke(app, ["format", "வணக்கம்", "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    assert "<வணக்கம்>" in result.output
    assert "load:" in result.output and "format:" in result.output
    mode, passed_cfg, f = made[0]
    assert mode == "english" and passed_cfg.mode == "english" and f.loads == 1

    result = CliRunner().invoke(
        app, ["format", "x", "--mode", "tamil", "--config", str(tmp_path / "none.toml")]
    )
    assert result.exit_code == 0, result.output
    assert made[1][0] == "tamil"
