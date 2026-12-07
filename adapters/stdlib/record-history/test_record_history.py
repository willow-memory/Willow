"""history: each row of the record said as what happened, by day, with no
words the record doesn't keep; and nothing written."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location(
    "record-history", HERE / "record_history.py"
)
hs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hs)


def k(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *argv], capture_output=True, text=True
    )


def life(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "dentist.txt").write_text("The dentist is on Tuesday at 3pm.\n")
    b = tmp_path / "box"
    k(
        "init",
        "--box",
        str(b),
        "--pile",
        str(pile),
        "--key",
        str(tmp_path / "key"),
        "--now",
        "2026-10-23T09:12:00Z",
    )
    served = json.loads(
        k(
            "bite",
            "--box",
            str(b),
            "--now",
            "2026-10-23T09:13:00Z",
            "when is the dentist",
        ).stdout
    )["served"]
    k("bite", "--box", str(b), "--now", "2026-10-24T08:00:00Z", "where is my passport")
    k("bite", "--box", str(b), "--now", "2026-10-24T08:01:00Z", "where is my passport")
    k("bite", "--box", str(b), "--now", "2026-10-24T08:02:00Z", "when is the dentist")
    rows = [{"path": "dentist.md", "data": "SECRET-ANSWER Tuesday 3pm", "cites": [served[0]["id"]], "claim": "the note"},
            {"path": "../out", "data": "x", "cites": [], "claim": "x"}]  # fmt: skip
    (tmp_path / "s.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    k(
        "propose",
        "--box",
        str(b),
        "--file",
        str(tmp_path / "s.jsonl"),
        "--now",
        "2026-10-24T09:20:00Z",
    )
    k("out", "--box", str(b), "--now", "2026-10-24T09:20:30Z")
    subj = json.loads((b / "record.jsonl").read_text().splitlines()[-3])["subject"]
    k("seal", "--box", str(b), subj, "--now", "2026-10-24T09:21:00Z")
    k("bite", "--box", str(b), "--now", "2026-10-24T09:22:00Z", "when is the dentist")
    return b


def test_each_row_is_said_as_what_happened_by_day(tmp_path, capsys):
    b = life(tmp_path)
    assert hs.main(["--box", str(b)]) == 0
    out = capsys.readouterr().out
    assert out == (
        "record-history: populated, 10 things on your record over 2 days\n"
        "## 2026-10-23\n"
        "  09:12  You started your record.\n"
        "  09:13  You asked a question. Your files held it: dentist.txt:1.\n"
        "## 2026-10-24\n"
        "  08:00  You asked a question. Nothing in your folder held it.\n"
        "  08:01  You asked a question again (2nd time). Nothing in your folder held it.\n"
        "  08:02  You asked a question again (2nd time). Your files held it: dentist.txt:1.\n"
        "  09:20  A suggestion was handed in for dentist.md. It waits for you.\n"
        "  09:20  A suggestion was turned away at the door: a path is plain and relative, inside the box.\n"
        "  09:20  You looked at what was waiting: 1 suggestion.\n"
        "  09:21  You approved the suggestion for dentist.md.\n"
        "  09:22  You asked a question again (3rd time). Your approved answer for dentist.md answered it.\n"
    )


def test_json_is_the_same_report(tmp_path, capsys):
    b = life(tmp_path)
    assert (
        hs.main(
            ["--box", str(b), "--json", "--days", "1", "--now", "2026-10-24T12:00:00Z"]
        )
        == 0
    )
    doc = json.loads(capsys.readouterr().out)
    assert doc["addon"] == "record-history" and doc["state"] == "populated"
    assert doc["said"] == "8 things on your record over 1 day"
    assert [g["name"] for g in doc["groups"]] == ["2026-10-24"]
    assert doc["groups"][0]["rows"][0] == {
        "where": "08:00",
        "what": "You asked a question. Nothing in your folder held it.",
    }


def test_one_thing_on_one_day_is_said_in_the_singular(tmp_path, capsys):
    pile = tmp_path / "pile"
    pile.mkdir()
    b = tmp_path / "box"
    k("init", "--box", str(b), "--pile", str(pile), "--key", str(tmp_path / "key"),
      "--now", "2026-10-23T09:12:00Z")  # fmt: skip
    assert hs.main(["--box", str(b)]) == 0
    assert capsys.readouterr().out == (
        "record-history: populated, 1 thing on your record over 1 day\n"
        "## 2026-10-23\n"
        "  09:12  You started your record.\n"
    )


def test_no_words_the_record_doesnt_keep(tmp_path, capsys):
    b = life(tmp_path)
    hs.main(["--box", str(b)])
    out = capsys.readouterr().out
    for word in ("dentist is", "passport", "SECRET-ANSWER", "Tuesday", "the note"):
        assert word not in out


def test_it_writes_nothing(tmp_path):
    b = life(tmp_path)
    before = {p: p.read_bytes() for p in b.rglob("*") if p.is_file()}
    assert hs.main(["--box", str(b)]) == 0
    assert {p: p.read_bytes() for p in b.rglob("*") if p.is_file()} == before


def test_the_last_n_days_only(tmp_path, capsys):
    b = life(tmp_path)
    assert (
        hs.main(["--box", str(b), "--days", "1", "--now", "2026-10-24T12:00:00Z"]) == 0
    )
    out = capsys.readouterr().out
    assert "2026-10-23" not in out and "2026-10-24" in out
    capsys.readouterr()
    assert (
        hs.main(["--box", str(b), "--days", "1", "--now", "2026-11-30T00:00:00Z"]) == 0
    )
    assert capsys.readouterr().out == (
        "record-history: empty, nothing on your record in that window\n"
    )
    assert (
        hs.main(
            ["--box", str(b), "--days", "1", "--now", "2026-11-30T00:00:00Z", "--json"]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == {
        "addon": "record-history",
        "state": "empty",
        "said": "nothing on your record in that window",
        "groups": [],
    }


def test_a_row_of_another_kind_is_named_not_guessed(tmp_path):
    b = life(tmp_path)
    hs.kernel.append(b, "2026-10-25T00:00:00Z", "verdict", who="ci", gate="lint")
    rows, _ = hs.kernel.read(b / "record.jsonl")
    assert hs.sentences(b, rows)[-1] == (
        "2026-10-25T00:00:00Z",
        "A verdict row, written by ci.",
    )


def test_a_words_list_given_to_the_record_is_said_as_the_person_did_it():
    rows = [{"kind": "words", "who": "kernel", "words_sha256": "ab", "was_sha256": "",
             "ts": "2026-01-01T00:00:00Z"},
            {"kind": "words", "who": "kernel", "words_sha256": "cd", "was_sha256": "ab",
             "ts": "2026-01-02T00:00:00Z"}]  # fmt: skip
    assert [s for _, s in hs.sentences(Path("."), rows)] == [
        "You gave your record a words list.",
        "You gave your record another words list.",
    ]


def test_echo_only_and_ordinals():
    rows = [
        {
            "kind": "bite",
            "bite_key": "a",
            "served": [{"where": "f:1", "echo": True}],
            "ts": "2026-01-01T00:00:00Z",
        }
    ]
    assert (
        hs.sentences(Path("."), rows)[0][1]
        == "You asked a question. Your files only asked it back."
    )
    assert [hs.nth(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 111)] == [
        "1st",
        "2nd",
        "3rd",
        "4th",
        "11th",
        "12th",
        "13th",
        "21st",
        "22nd",
        "23rd",
        "111th",
    ]
    looked = [{"kind": "out", "ts": "2026-01-01T00:00:00Z"}]  # a row with no count kept
    assert (
        hs.sentences(Path("."), looked)[0][1]
        == "You looked at what was waiting: nothing."
    )
    many = [{"where": f"f{i}:1"} for i in range(5)]
    assert hs.places(many) == "f0:1, f1:1, f2:1 and 2 more"


def test_a_broken_record_is_refused(tmp_path, capsys):
    b = life(tmp_path)
    rec = b / "record.jsonl"
    rec.write_bytes(rec.read_bytes().replace(b'"bite"', b'"bitE"', 1))
    assert hs.main(["--box", str(b)]) == 2
    assert "doesn't verify" in capsys.readouterr().err


def test_a_bad_command_line_says_how_to_run_it(tmp_path, capsys):
    b = life(tmp_path)
    for argv in (
        [],
        ["--box"],
        ["--box", str(b), "--days", "x"],
        ["--box", str(b), "more"],
    ):
        assert hs.main(argv) == 2
    assert hs.main(["--box", str(tmp_path)]) == 2
    assert hs.main(["--box", str(b), "--days", "1", "--now", "soon"]) == 2


def test_a_changed_check_is_said_in_counts():
    rows = [
        {
            "kind": "changed",
            "first": True,
            "files": {"a": "1", "b": "2"},
            "ts": "2026-01-01T00:00:00Z",
        },
        {
            "kind": "changed",
            "new": {"c": "3"},
            "edited": {},
            "deleted": ["a", "b"],
            "ts": "2026-01-02T00:00:00Z",
        },
        {
            "kind": "changed",
            "new": {},
            "edited": {},
            "deleted": [],
            "ts": "2026-01-03T00:00:00Z",
        },
    ]
    said = [s for _, s in hs.sentences(Path("."), rows)]
    assert said == [
        "You fingerprinted your folder: 2 files.",
        "You checked what changed in your folder: 1 new, 2 deleted.",
        "You checked what changed in your folder: nothing had.",
    ]


def test_a_no_is_said_as_turned_down(tmp_path, capsys):
    b = life(tmp_path)
    at = ["--now", "2026-10-24T09:30:00Z"]
    served = json.loads(
        k("bite", "--box", str(b), *at, "what day is the dentist on").stdout
    )["served"]
    row = {
        "path": "guess.md",
        "data": "Monday",
        "cites": [served[0]["id"]],
        "claim": "a guess",
    }
    (tmp_path / "g.jsonl").write_text(json.dumps(row) + "\n")
    k("propose", "--box", str(b), "--file", str(tmp_path / "g.jsonl"), *at)
    subj = json.loads((b / "record.jsonl").read_text().splitlines()[-1])["subject"]
    assert (
        k("decline", "--box", str(b), subj, "--now", "2026-10-24T09:31:00Z").returncode
        == 0
    )
    assert hs.main(["--box", str(b)]) == 0
    assert (
        "  09:31  You turned down the suggestion for guess.md."
        in capsys.readouterr().out
    )


def test_an_approved_answers_path_is_said_only_while_its_file_stands(tmp_path, capsys):
    b = life(tmp_path)
    f = next((b / "proposals").glob("*.json"))
    held = f.read_text()
    f.write_text(json.dumps({**json.loads(held), "path": "elsewhere.md"}))
    assert hs.main(["--box", str(b)]) == 0
    out = capsys.readouterr().out
    assert "elsewhere.md" not in out
    assert "A suggestion was handed in for an answer. It waits for you." in out
    assert "You approved the suggestion for an answer." in out
    assert "Your approved answer for an answer answered it." in out
    f.write_text(held)
    hs.main(["--box", str(b)])
    assert "You approved the suggestion for dentist.md." in capsys.readouterr().out


def test_a_passage_whose_file_is_gone_is_said_to_be_no_longer_in_the_box(
    tmp_path, capsys
):
    b = life(tmp_path)
    (tmp_path / "pile" / "dentist.txt").unlink()
    assert hs.main(["--box", str(b)]) == 0
    out = capsys.readouterr().out
    assert "dentist.txt" not in out
    assert (
        "  09:13  You asked a question. Your files held it: "
        "a file no longer in the box.\n" in out
    )
