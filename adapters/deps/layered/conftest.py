"""conftest.py: a Qwen2-shaped model of a few kilobytes, for the tests.

Two layers, a hidden size of 16, two heads, and a byte-level vocabulary of
the 256 bytes with three chat markers: enough for AirLLM to split it, run it
a layer at a time and generate, from weights drawn under a fixed seed. What
it says is noise; that it says it in this process, the same way twice, is
what the tests need.

Its `model` fixture writes one into the test's own folder, and `layers`
splits it there: the tests' own writes, not the add-on's.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def write(folder: Path, seed: int = 0) -> Path:
    import torch
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers
    from transformers import PreTrainedTokenizerFast, Qwen2Config, Qwen2ForCausalLM

    folder.mkdir(parents=True)
    vocab = {c: i for i, c in enumerate(sorted(pre_tokenizers.ByteLevel.alphabet()))}
    for mark in ("<|im_start|>", "<|im_end|>", "<|endoftext|>"):
        vocab[mark] = len(vocab)
    tok = Tokenizer(models.BPE(vocab=vocab, merges=[]))
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    fast = PreTrainedTokenizerFast(tokenizer_object=tok, eos_token="<|im_end|>",
                                   pad_token="<|endoftext|>",
                                   additional_special_tokens=["<|im_start|>"])  # fmt: skip
    fast.chat_template = (
        "{% for m in messages %}<|im_start|>{{ m['role'] }}\n{{ m['content'] }}<|im_end|>\n"
        "{% endfor %}{% if add_generation_prompt %}<|im_start|>assistant\n{% endif %}"
    )
    fast.save_pretrained(folder)
    cfg = Qwen2Config(vocab_size=len(vocab), hidden_size=16, intermediate_size=32,
                      num_hidden_layers=2, num_attention_heads=2, num_key_value_heads=2,
                      max_position_embeddings=8192, tie_word_embeddings=False,
                      eos_token_id=vocab["<|im_end|>"], pad_token_id=vocab["<|endoftext|>"])  # fmt: skip
    torch.manual_seed(seed)
    Qwen2ForCausalLM(cfg).to(torch.bfloat16).save_pretrained(
        folder, safe_serialization=True
    )
    return folder


@pytest.fixture(scope="session")
def made(tmp_path_factory) -> tuple[Path, Path]:
    """One tiny model and its split, made once for the session."""
    root = tmp_path_factory.mktemp("tiny")
    model = write(root / "tiny-qwen")
    layers = root / "tiny-layers"
    got = subprocess.run([sys.executable, str(HERE / "layered.py"), "split",
                          "--from", str(model), "--to", str(layers)],
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0, got.stdout + got.stderr
    return model, layers


@pytest.fixture
def model(made) -> Path:
    return made[0]


@pytest.fixture
def layers(made) -> Path:
    return made[1]
