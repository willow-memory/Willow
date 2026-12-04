"""layered: a model run here a layer at a time by AirLLM answers from what
the kernel served, and its reply waits on your seal.

The real model is conftest's: AirLLM splits it, loads it a layer at a time
and generates, the same way twice, but what it says is noise and cites
nothing. The flow from a reply to a proposal is held with a stand-in model
passed where the loaded one would be."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
SCRIPT = HERE / "layered.py"
NOW = ["--now", "2026-12-04T00:00:00Z"]
Q = "what goes in biscochitos"
_spec = importlib.util.spec_from_file_location("willow_layered", SCRIPT)
ly = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ly)


def k(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(KERNEL), *map(str, argv), *NOW],
                          capture_output=True, text=True, encoding="utf-8")  # fmt: skip


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, argv)],
                          capture_output=True, text=True, encoding="utf-8")  # fmt: skip


@pytest.fixture
def box(tmp_path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "recipes.txt").write_text(
        "Biscochitos: lard, not butter, and a spoonful of anise seed.\n\n"
        "The gate by the acequia sticks in winter.\n"
    )
    b = tmp_path / "box"
    assert (
        k("init", "--box", b, "--pile", pile, "--key", tmp_path / "key").returncode == 0
    )
    return b


def kinds(box: Path) -> list[str]:
    return [json.loads(line)["kind"]
            for line in (box / "record.jsonl").read_text().splitlines()]  # fmt: skip


class StandIn:
    """Says `reply`; keeps the chats it was given."""

    def __init__(self, reply="Lard, not butter, and anise seed [1].", fail=None):
        self.reply, self.fail, self.asked = reply, fail, []


def ask_with(monkeypatch, capsys, stand_in, *argv) -> tuple[int, str]:
    def answer(model, chat):
        model.asked.append(chat)
        if model.fail:
            raise model.fail
        return model.reply

    monkeypatch.setattr(ly, "load", lambda model, layers: stand_in)
    monkeypatch.setattr(ly, "answer", answer)
    code = ly.main(["ask", *map(str, argv)])
    return code, capsys.readouterr().out


# ── the real thing: AirLLM, a layer at a time, in this process ─────────────


def test_split_cuts_the_model_into_layers_and_lists_each_file(model, layers):
    listed = json.loads((layers / "layered.json").read_text())
    assert listed["model"] == "tiny-qwen"
    names = sorted(listed["files"])
    assert [n for n in names if n.endswith(".safetensors")] == [
        "splitted_model/lm_head.safetensors", "splitted_model/model.embed_tokens.safetensors",
        "splitted_model/model.layers.0.safetensors", "splitted_model/model.layers.1.safetensors",
        "splitted_model/model.norm.safetensors"]  # fmt: skip
    for name, digest in listed["files"].items():
        assert hashlib.sha256((layers / name).read_bytes()).hexdigest() == digest
    assert ly.whole(layers) is None


def test_ask_runs_the_model_here_and_answers_the_same_way_twice(box, model, layers):
    before = sorted(p.name for p in layers.rglob("*"))
    first = run("ask", "--box", box, "--model", model, "--layers", layers, *NOW, Q)
    second = run("ask", "--box", box, "--model", model, "--layers", layers, *NOW, Q)
    assert first.returncode == 42, first.stdout + first.stderr
    assert first.stdout == second.stdout, "greedy: the same reply"
    assert first.stdout.endswith("cited no passage; proposed to no one\n")
    assert "found local checkpoint" not in first.stdout, "AirLLM's words go to stderr"
    assert kinds(box) == ["boot", "bite", "bite"], "bitten each time, nothing proposed"
    assert sorted(p.name for p in layers.rglob("*")) == before, "the split, only read"


def test_each_load_answers_the_same_chat_the_same_way(model, layers):
    chat = [
        {"role": "user", "content": "Passages:\n\n[1] (a:1)\nLard.\n\nQuestion: what"}
    ]
    first = ly.answer(ly.load(model, layers), chat)
    assert isinstance(first, str) and first
    assert first == ly.answer(ly.load(model, layers), chat)


def test_enough_stops_the_reply_where_the_caller_has_what_it_wants(model, layers):
    chat = [
        {"role": "user", "content": "Passages:\n\n[1] (a:1)\nLard.\n\nQuestion: what"}
    ]
    m = ly.load(model, layers)
    whole = ly.answer(m, chat)
    cut = ly.answer(m, chat, enough=lambda said: len(said) >= 3)
    assert len(cut) < len(whole) and whole.startswith(cut) and len(cut) >= 3
    assert ly.answer(m, chat, enough=lambda said: False) == whole, (
        "never enough: all of it"
    )


def test_a_split_that_isnt_whole_or_has_changed_is_never_loaded(
    box, model, layers, tmp_path
):
    copy = tmp_path / "copy"
    shutil.copytree(layers, copy)
    (copy / "splitted_model" / "model.layers.1.safetensors").unlink()
    got = run("ask", "--box", box, "--model", model, "--layers", copy, *NOW, Q)
    assert got.returncode == 42
    assert (
        got.stdout
        == f"the model didn't answer: {copy} isn't the split layered.json lists: split it again\n"
    )
    assert not (copy / "splitted_model" / "model.layers.1.safetensors").exists(), (
        "not cut again"
    )
    (copy / "layered.json").unlink()
    got = run("ask", "--box", box, "--model", model, "--layers", copy, *NOW, Q)
    assert (
        got.stdout
        == f"the model didn't answer: {copy} has no layered.json: split it first\n"
    )
    (copy / "layered.json").write_text('{"files": {}}')
    assert ly.whole(copy) == f"{copy}/layered.json lists no files"
    assert "proposal" not in kinds(box)


def test_split_refuses_what_it_would_write_over_or_beside(model, layers, tmp_path):
    got = run("split", "--from", model, "--to", layers)
    assert got.returncode == 2 and "is already there" in got.stderr
    got = run("split", "--from", model, "--to", tmp_path / "missing" / "layers")
    assert got.returncode == 2 and "is not a folder" in got.stderr
    empty = tmp_path / "empty"
    empty.mkdir()
    got = run("split", "--from", empty, "--to", tmp_path / "l")
    assert got.returncode == 2 and "not a model's folder of safetensors" in got.stderr
    assert not (tmp_path / "l").exists()


def test_a_folder_that_isnt_a_model_doesnt_split(tmp_path):
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "model.safetensors").write_bytes(b"not safetensors")
    got = run("split", "--from", bad, "--to", tmp_path / "l")
    assert got.returncode == 42 and got.stdout.startswith("couldn't split bad (")


def test_nothing_served_loads_no_model(box, tmp_path):
    got = run("ask", "--box", box, "--model", tmp_path, "--layers", tmp_path / "none",
              *NOW, "how tall is the moon")  # fmt: skip
    assert got.returncode == 42
    assert got.stdout == "nothing in your folder holds that; no model was loaded\n"


# ── the flow, with a stand-in where the loaded model would be ──────────────


def test_a_reply_citing_a_served_passage_waits_on_your_seal(
    box, model, layers, monkeypatch, capsys
):
    stand_in = StandIn()
    code, out = ask_with(monkeypatch, capsys, stand_in, "--box", box, "--model", model,
                         "--layers", layers, *NOW, Q)  # fmt: skip
    assert code == 0, out
    lines = out.splitlines()
    assert lines[0] == "Lard, not butter, and anise seed [1]."
    assert re.fullmatch(r"pass  proposal:[0-9a-f]{64}  waiting on your seal", lines[1])
    user = stand_in.asked[0][1]["content"]
    assert "anise seed" in user and "acequia" not in user, "only what was served"
    prop = json.loads(
        (box / "proposals" / f"{lines[1].split()[1][9:]}.json").read_text()
    )
    digest = hashlib.sha256((layers / "layered.json").read_bytes()).hexdigest()
    assert prop["claim"] == (f"tiny-qwen in this process, a layer at a time (layers sha256 {digest},"
                             " temperature 0, seed 0) answered from 1 of the 1 passages served")  # fmt: skip
    assert str(model.parent) not in prop["claim"], (
        "the model's name, never where it lives"
    )
    assert prop["path"] == "answers/what-goes-in-biscochitos.md"
    assert kinds(box)[-2:] == ["bite", "proposal"]
    assert k("verify", "--box", box).returncode == 0


def test_a_reply_citing_nothing_or_only_citing_is_proposed_to_no_one(
    box, model, layers, monkeypatch, capsys
):
    code, out = ask_with(monkeypatch, capsys, StandIn("Lard, I think."), "--box", box,
                         "--model", model, "--layers", layers, *NOW, Q)  # fmt: skip
    assert (
        code == 42 and out == "Lard, I think.\ncited no passage; proposed to no one\n"
    )
    for only in ("[1]", "[1] (notes/biscochitos.md:3)\n"):
        code, out = ask_with(monkeypatch, capsys, StandIn(only), "--box", box,
                             "--model", model, "--layers", layers, *NOW, Q)  # fmt: skip
        assert code == 42
        assert out.endswith(
            "cited a passage and said nothing else; proposed to no one\n"
        )
    assert "proposal" not in kinds(box)


def test_a_model_that_fails(box, model, layers, monkeypatch, capsys):
    code, out = ask_with(monkeypatch, capsys, StandIn(fail=RuntimeError("boom")), "--box",
                         box, "--model", model, "--layers", layers, *NOW, Q)  # fmt: skip
    assert code == 42 and out == "the model didn't answer: tiny-qwen (RuntimeError)\n"


def test_a_voice_comes_before_the_rule(
    box, model, layers, monkeypatch, capsys, tmp_path
):
    voice = tmp_path / "voice.md"
    voice.write_text("You are terse.\n")
    stand_in = StandIn()
    ask_with(monkeypatch, capsys, stand_in, "--box", box, "--model", model, "--layers",
             layers, "--system", voice, *NOW, Q)  # fmt: skip
    assert stand_in.asked[0][0]["content"].startswith(
        "You are terse.\n\nAnswer only from the numbered passages"
    )


def test_an_answer_sealed_already_is_given_and_nothing_is_loaded(
    box, model, layers, monkeypatch, capsys
):
    _, out = ask_with(monkeypatch, capsys, StandIn(), "--box", box, "--model", model,
                      "--layers", layers, *NOW, Q)  # fmt: skip
    subj = re.search(r"proposal:[0-9a-f]{64}", out).group(0)
    assert k("seal", "--box", box, subj).returncode == 0
    stand_in = StandIn()
    code, out = ask_with(monkeypatch, capsys, stand_in, "--box", box, "--model", model,
                         "--layers", layers, *NOW, Q)  # fmt: skip
    assert (
        code == 0 and out == "sealed already: Lard, not butter, and anise seed [1].\n"
    )
    assert stand_in.asked == []


def test_without_airllm_it_refuses_and_names_it(
    box, model, layers, monkeypatch, capsys
):
    real = importlib.util.find_spec
    monkeypatch.setattr(ly.importlib.util, "find_spec",
                        lambda name, *a: None if name == "airllm" else real(name, *a))  # fmt: skip
    code = ly.main(
        ["ask", "--box", str(box), "--model", str(model), "--layers", str(layers), Q]
    )
    assert code == 2 and "AirLLM isn't installed" in capsys.readouterr().err
    assert kinds(box) == ["boot"], "refused before the kernel is asked"


def test_a_bad_command_line_is_refused(box, model, layers, tmp_path):
    for argv in ([], ["talk"], ["split"], ["split", "--from", model],
                 ["split", "--from", model, "--to", tmp_path / "x", "more"],
                 ["split", "--from", model, "--from", model, "--to", tmp_path / "x"],
                 ["ask", "--box", box, "--model", model, Q],
                 ["ask", "--box", box, "--layers", layers, Q],
                 ["ask", "--box", box, "--model", model, "--layers", layers],
                 ["ask", "--box", box, "--model", model, "--layers", layers, Q, "more"],
                 ["ask", "--box", box, "--model", model, "--layers", layers, " "],
                 ["ask", "--box", box, "--model", "", "--layers", layers, Q],
                 ["ask", "--box", box, "--model", model, "--layers", layers, "--checked", Q]):  # fmt: skip
        got = run(*argv)
        assert got.returncode == 2 and "layered.py" in got.stderr, argv
    got = run(
        "ask", "--box", box, "--model", tmp_path / "missing", "--layers", layers, Q
    )
    assert got.returncode == 2 and "not a folder" in got.stderr
    got = run("ask", "--box", box, "--model", model, "--layers", layers, "--system",
              tmp_path / "missing.md", Q)  # fmt: skip
    assert got.returncode == 2 and "can't read" in got.stderr
    got = run("ask", "--box", tmp_path, "--model", model, "--layers", layers, Q)
    assert got.returncode == 2 and got.stdout == "" and "refused" in got.stderr
