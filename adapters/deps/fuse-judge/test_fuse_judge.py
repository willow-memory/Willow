"""fuse-judge's tests: stand-ins for both models (no test goes online), a real
scan index and a real SQLite BM25. The cut-off is a setting that decides what
is served; something missing is a refusal, never a skip."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCAN = ROOT / "adapters" / "stdlib" / "batch-ask" / "scan.py"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "adapters" / "stdlib" / "batch-ask"))
import fuse_judge as fj  # noqa: E402

CORPUS = {
    "a.md": "the client owed money on an invoice\n\nthe client paid the payment late\n",
    "b.md": "a payment cleared from the client account\n\nmore about trains and timetables\n",
    "c.md": "unrelated notes about the weather and the garden\n",
}
Q = "which invoice payment is owed by the client"
WORDS = {"invoice", "payment", "owed", "client"}


def index(tmp: Path) -> Path:
    src = tmp / "src"
    for rel, text in CORPUS.items():
        p = src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    out = tmp / "ix"
    subprocess.run([sys.executable, str(SCAN), "index", "--from", str(src), "--to", str(out)],
                   check=True, capture_output=True)  # fmt: skip
    return out


def vec(text: str):
    """A stand-in embedding: counts of words in 16 hashed buckets."""
    import numpy as np

    v = np.zeros(16)
    for w in text.lower().split():
        v[sum(map(ord, w)) % 16] += 1
    return v


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch):
    """Embedding by hashed words; a reader that scores 4 for each of the
    of the four words a question and a passage both hold, less 8: none -8,
    two 0, three 4."""
    monkeypatch.setitem(fj.MODELS, "embed", (lambda ts: [vec(t) for t in ts], vec))
    monkeypatch.setitem(
        fj.MODELS,
        "read",
        lambda q, ts: [
            4.0 * len(WORDS & set(q.lower().split()) & set(t.lower().split())) - 8
            for t in ts
        ],
    )


def ask(capsys, ix: Path, *argv: str):
    code = fj.main(["ask", "--index", str(ix), *argv])
    out = capsys.readouterr()
    return code, [json.loads(x) for x in out.out.splitlines()], out.err


def test_a_bad_command_line_is_refused():
    assert fj.main([]) == 2 and fj.main(["rank"]) == 2
    assert fj.main(["ask", "--index", "x"]) == 2  # no question
    assert fj.main(["ask", "--index", "x", "--top", "0", "q"]) == 2
    assert fj.main(["ask", "--nope", "q"]) == 2


def test_the_cut_off_is_a_name_or_a_number_and_nothing_else():
    assert fj.cut_of("loose") == -7.0 and fj.cut_of("strict") == 1.0
    assert (
        fj.cut_of("strictest") == 3.0
        and fj.cut_of("2.5") == 2.5
        and fj.cut_of(0) == 0.0
    )
    for bad in ("soft", "", None, True):
        with pytest.raises(ValueError):
            fj.cut_of(bad)


def test_the_flag_beats_the_file_beats_the_default(tmp_path):
    f = tmp_path / "s.json"
    assert fj.setting(None, None) == ("loose", -7.0)
    f.write_text('{"judge": "strictest"}')
    assert fj.setting(None, f) == ("strictest", 3.0)
    assert fj.setting("strict", f) == ("strict", 1.0)
    f.write_text("{}")
    assert fj.setting(None, f) == ("loose", -7.0)
    for bad in ("not json", "[1]", '{"judge": "soft"}'):
        f.write_text(bad)
        with pytest.raises(ValueError):
            fj.setting(None, f)
    with pytest.raises(
        ValueError
    ):  # a settings file that isn't there is said, not ignored
        fj.setting(None, tmp_path / "missing.json")


def test_loose_serves_what_strict_refuses_and_empty_says_how_near(tmp_path, capsys):
    ix = index(tmp_path)
    code, (loose,), _ = ask(capsys, ix, Q)
    assert code == 0 and loose["state"] == "populated" and loose["setting"] == "loose"
    scores = [s["score"] for s in loose["served"]]
    assert scores == sorted(scores, reverse=True) and min(scores) >= -7
    _, (strict,), _ = ask(capsys, ix, "--judge", "strict", Q)
    assert all(s["score"] >= 1 for s in strict["served"])
    assert len(strict["served"]) < len(loose["served"])
    code, (most,), _ = ask(
        capsys, ix, "--judge", "5", Q
    )  # nothing holds all four words
    assert code == 42 and most["state"] == "empty" and most["served"] == []
    assert most["cut"] == 5.0 and most["best"] == max(scores)


def test_each_passage_is_a_real_one_with_a_place_and_the_readers_score(
    tmp_path, capsys
):
    import scan

    ix = index(tmp_path)
    _, (doc,), _ = ask(capsys, ix, "--top", "2", Q)
    ids = {c["id"] for c in scan.passages(ix)}
    assert 0 < len(doc["served"]) <= 2
    for n, s in enumerate(doc["served"], 1):
        assert s["rank"] == n and s["id"] in ids and ":" in s["where"]
        assert isinstance(s["score"], float) and s["text"]


def test_nothing_in_common_is_empty_with_exit_42(tmp_path, capsys):
    ix = index(tmp_path)
    code, (doc,), _ = ask(capsys, ix, "zebra quartz")
    assert code == 42 and doc["state"] == "empty"
    assert doc["best"] is not None and doc["best"] < -7


def test_a_questions_file_asks_each_and_names_it(tmp_path, capsys):
    ix = index(tmp_path)
    qf = tmp_path / "qs.txt"
    qf.write_text(f"one\t{Q}\ntwo\tzebra quartz\n")
    code, docs, _ = ask(capsys, ix, "--questions", str(qf))
    assert code == 0  # one of them served
    assert [d["question"] for d in docs] == ["one", "two"]
    assert docs[0]["served"] and not docs[1]["served"]


def test_punctuation_in_a_question_does_not_break_the_word_match(tmp_path, capsys):
    ix = index(tmp_path)
    q = fj.match_query('"owed" -- (client)? NOT OR * invoice:')
    assert q and set(q.split()) <= {
        '"owed"',
        '"client"',
        '"invoice"',
        '"not"',
        '"or"',
        "OR",
    }
    code, (doc,), _ = ask(capsys, ix, '"owed" -- (client)? NOT OR * invoice:')
    assert doc["state"] in ("populated", "empty")  # it answered; it did not raise
    assert fj.match_query("the of and") == ""


def test_a_bad_cut_off_or_index_is_refused_before_any_model(
    tmp_path, capsys, monkeypatch
):
    def boom(*a):
        raise AssertionError("a model was touched")

    monkeypatch.setitem(fj.MODELS, "embed", (boom, boom))
    monkeypatch.setitem(fj.MODELS, "read", boom)
    ix = index(tmp_path)
    code, _, err = ask(capsys, ix, "--judge", "soft", Q)
    assert code == 2 and "soft" in err
    assert fj.main(["ask", "--index", str(tmp_path / "nope"), Q]) == 2
    assert "refused" in capsys.readouterr().err


def test_a_missing_package_is_refused_not_skipped(monkeypatch):
    monkeypatch.delitem(fj.MODELS, "embed")
    monkeypatch.delitem(fj.MODELS, "read")
    monkeypatch.setitem(sys.modules, "model2vec", None)
    monkeypatch.setitem(sys.modules, "fastembed", None)
    assert fj.missing() == ["model2vec", "fastembed"]
    assert fj.main(["ask", "--index", "x", "q"]) == 2
