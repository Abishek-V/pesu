import sys
import types

import pytest


@pytest.fixture
def fake_mlx_lm(monkeypatch):
    calls = types.SimpleNamespace(loads=[], prompts=[], kwargs=[], samplers=[], messages=[])
    reply = types.SimpleNamespace(text='Here is the translation: "This house costs 5,000,000."')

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
