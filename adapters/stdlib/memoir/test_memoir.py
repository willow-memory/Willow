"""memoir's tests: a question at a time, your words kept, a follow-up after
an answer and never after a skip, the week between, and the box's prompts."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"

QS = """\
# a list of our own
What rally was your first one?
then: What do you remember about the ride there?
What club did you ride with?
"""


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "memoir.py"), *args], capture_output=True, text=True
    )


def setup(tmp: Path) -> tuple[Path, Path]:
    folder = tmp / "mine"
    folder.mkdir()
    qs = tmp / "questions.txt"
    qs.write_text(QS)
    return folder, qs


def ask(folder: Path, qs: Path, *more: str) -> tuple[dict, int]:
    got = run("ask", "--to", str(folder), "--questions", str(qs), "--json", *more)
    return json.loads(got.stdout), got.returncode


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "memoir.py" in got.stderr


def test_the_first_question_waits_on_you(tmp_path):
    folder, qs = setup(tmp_path)
    doc, code = ask(folder, qs, "--now", "2026-12-02")
    assert code == 42 and doc["state"] == "populated"
    assert doc["said"] == "question 1 of 3: What rally was your first one?"
    assert doc["groups"] == [
        {
            "name": None,
            "rows": [
                {"where": "question 1 of 3", "what": "What rally was your first one?"}
            ],
        }
    ]
    assert list(folder.iterdir()) == []  # ask writes nothing


def test_an_answer_is_kept_as_said_in_a_file_of_its_own(tmp_path):
    folder, qs = setup(tmp_path)
    said = "  Amerivespa 2004.\n\nWe rode down in the rain.  \n\n"
    got = run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        said,
    )
    assert got.returncode == 0, got.stderr
    path = folder / "2026-12-02-what-rally-was-your-first-one.md"
    assert str(path) in got.stdout and "question 1 of 3" in got.stdout
    assert path.read_text() == (
        "# What rally was your first one?\n\nAnswered 2026-12-02.\n\n"
        "Amerivespa 2004.\n\nWe rode down in the rain.\n"
    )


def test_an_answer_from_a_file(tmp_path):
    folder, qs = setup(tmp_path)
    note = tmp_path / "note.txt"
    note.write_text("Gotham, 2003.\n")
    got = run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--file",
        str(note),
    )
    assert got.returncode == 0
    assert (
        (folder / "2026-12-02-what-rally-was-your-first-one.md")
        .read_text()
        .endswith("\nGotham, 2003.\n")
    )


def test_the_next_waits_a_week_then_follows_with_your_answer(tmp_path):
    folder, qs = setup(tmp_path)
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        "Gotham.",
    )
    doc, code = ask(folder, qs, "--now", "2026-12-08")
    assert (code, doc["state"]) == (0, "empty") and doc["groups"] == []
    assert (
        doc["said"]
        == "the next question comes on 2026-12-09, a week after the last (1 answered)"
    )
    doc, code = ask(folder, qs, "--now", "2026-12-09")
    assert code == 42
    assert doc["said"] == "question 2 of 3: What do you remember about the ride there?"
    assert doc["groups"][1] == {
        "name": "you said",
        "rows": [
            {"where": "2026-12-02-what-rally-was-your-first-one.md", "what": "Gotham."}
        ],
    }


def test_every_sets_the_gap_and_zero_asks_now(tmp_path):
    folder, qs = setup(tmp_path)
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        "Gotham.",
    )
    doc, _ = ask(folder, qs, "--now", "2026-12-02", "--every", "3")
    assert doc["said"].startswith(
        "the next question comes on 2026-12-05, 3 days after the last"
    )
    doc, code = ask(folder, qs, "--now", "2026-12-02", "--every", "0")
    assert code == 42 and doc["said"].startswith("question 2 of 3")


def test_the_list_sets_its_own_pace_and_every_still_wins_for_one_ask(tmp_path):
    folder, qs = setup(tmp_path)
    qs.write_text("every: 3 days\n" + QS)
    run("answer", "--to", str(folder), "--questions", str(qs),
        "--now", "2026-12-02", "--text", "Gotham.")  # fmt: skip
    doc, code = ask(folder, qs, "--now", "2026-12-04")
    assert code == 0 and doc["said"].startswith(
        "the next question comes on 2026-12-05, 3 days after the last"
    )
    doc, code = ask(folder, qs, "--now", "2026-12-05")
    assert code == 42 and doc["said"] == (
        "question 2 of 3: What do you remember about the ride there?"
    ), "the pace line is not a question"
    doc, code = ask(folder, qs, "--now", "2026-12-02", "--every", "0")
    assert code == 42
    qs.write_text("Every: 0\n" + QS)
    doc, code = ask(folder, qs, "--now", "2026-12-02")
    assert code == 42, "0 asks whenever you ask"


def test_a_pace_that_isnt_whole_days_or_is_set_twice_is_refused(tmp_path):
    folder, qs = setup(tmp_path)
    for head, why in (("every: a week\n", "whole number of days"),
                      ("every: 3\nevery: 5\n", "set twice")):  # fmt: skip
        qs.write_text(head + QS)
        for verb in (["ask"], ["answer", "--text", "x"], ["skip"]):
            got = run(verb[0], "--to", str(folder), "--questions", str(qs), *verb[1:])
            assert got.returncode == 2 and why in got.stderr, (head, verb)
    assert not list(folder.iterdir())


def test_a_skip_is_kept_and_its_follow_up_never_asked(tmp_path):
    folder, qs = setup(tmp_path)
    got = run(
        "skip", "--to", str(folder), "--questions", str(qs), "--now", "2026-12-02"
    )
    assert got.returncode == 0 and "passed by" in got.stdout
    kept = folder / "2026-12-02-what-rally-was-your-first-one.md"
    assert (
        kept.read_text() == "# What rally was your first one?\n\nSkipped 2026-12-02.\n"
    )
    doc, _ = ask(folder, qs, "--now", "2026-12-09")
    assert doc["said"] == "question 3 of 3: What club did you ride with?"


def test_every_question_kept_is_empty_and_answer_refused(tmp_path):
    folder, qs = setup(tmp_path)
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        "Gotham.",
    )
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-09",
        "--text",
        "Wet.",
    )
    run("skip", "--to", str(folder), "--questions", str(qs), "--now", "2026-12-16")
    doc, code = ask(folder, qs, "--now", "2027-01-01")
    assert (code, doc["state"]) == (0, "empty")
    assert doc["said"] == "every question kept: 2 answered, 1 passed by"
    got = run("answer", "--to", str(folder), "--questions", str(qs), "--text", "more")
    assert got.returncode == 2 and "every question is kept" in got.stderr


def test_a_file_already_there_is_never_written_over(tmp_path):
    folder, qs = setup(tmp_path)
    there = folder / "2026-12-02-what-rally-was-your-first-one.md"
    there.write_text("my own notes\n")
    got = run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        "x",
    )
    assert got.returncode == 2 and "nothing is written over" in got.stderr
    assert there.read_text() == "my own notes\n"


def test_files_not_its_own_are_not_answers(tmp_path):
    folder, qs = setup(tmp_path)
    (folder / "notes.md").write_text("# What rally was your first one?\n\nI forget.\n")
    doc, _ = ask(folder, qs, "--now", "2026-12-02")
    assert doc["said"].startswith("question 1 of 3")


def test_its_own_questions_when_no_list_is_given(tmp_path):
    folder = tmp_path / "mine"
    folder.mkdir()
    got = run("ask", "--to", str(folder), "--now", "2026-12-02")
    assert got.returncode == 42
    assert got.stdout.startswith(
        "memoir: populated, question 1 of 13: Where were you born"
    )


def test_refusals(tmp_path):
    folder, qs = setup(tmp_path)
    bad = tmp_path / "bad.txt"
    for text, why in [
        ("then: What then?\n", "follows no question"),
        ("A?\nA?\n", "asked twice"),
        ("# nothing\n\n", "no questions"),
        ("A?\nthen:\n", "no question after"),
    ]:
        bad.write_text(text)
        got = run("ask", "--to", str(folder), "--questions", str(bad))
        assert got.returncode == 2 and why in got.stderr, text
    for args, why in [
        (["ask", "--to", str(tmp_path / "none")], "not a folder"),
        (["ask", "--to", str(folder), "--every", "a week"], "whole number"),
        (["ask", "--to", str(folder), "--now", "soon"], "--now"),
        (["ask", "--to", str(folder), "--box", str(tmp_path)], "not a box"),
        (
            ["ask", "--to", str(folder), "--questions", str(tmp_path / "none.txt")],
            "could not be read",
        ),
        (["answer", "--to", str(folder), "--text", "  \n"], "empty"),
        (
            ["answer", "--to", str(folder), "--file", str(tmp_path / "none.txt")],
            "could not be read",
        ),
        (["answer", "--to", str(folder), "--text", "a", "--file", str(qs)], "usage"),
        (["answer", "--to", str(folder)], "usage"),
        (["skip", "--to", str(folder), "--json"], "usage"),
        (["ask", "--to", str(folder), "--to", str(folder)], "usage"),
        (["ask"], "usage"),
    ]:
        got = run(*args)
        assert got.returncode == 2 and why in got.stderr, args
    assert not (tmp_path / "none").exists()


def test_the_box_prompts_from_what_you_said(tmp_path):
    folder, qs = setup(tmp_path)
    pile = tmp_path / "archive"
    (pile / "rallies").mkdir(parents=True)
    (pile / "rallies" / "gotham.txt").write_text(
        "title: Gotham Rally\nyear: 2003\nHeld under the Brooklyn Bridge\n"
    )
    (pile / "rallies" / "moab.txt").write_text(
        "title: Moab Rally\nyear: 2003\nRed rock canyons\n"
    )
    box = tmp_path / "box"
    key = tmp_path / "k.key"
    init = [
        sys.executable,
        str(KERNEL),
        "init",
        "--box",
        str(box),
        "--pile",
        str(pile),
        "--key",
        str(key),
    ]
    assert subprocess.run(init, capture_output=True).returncode == 0
    record = (box / "record.jsonl").read_bytes()
    said = "We went to Gotham. Then Moab, for the red rock canyons. Gotham again."
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        said,
    )
    doc, code = ask(folder, qs, "--now", "2026-12-09", "--box", str(box))
    assert code == 42
    assert doc["groups"][2] == {
        "name": "in the box",
        "rows": [
            {"where": "rallies/gotham.txt:1", "what": "title: Gotham Rally"},
            {"where": "rallies/moab.txt:3", "what": "Red rock canyons"},
        ],
    }
    assert (box / "record.jsonl").read_bytes() == record  # the record is only read


def test_its_own_answers_are_never_prompts(tmp_path):
    folder, qs = setup(tmp_path)
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "moab.txt").write_text("Moab Rally in the red rock canyons\n")
    box = tmp_path / "box"
    init = [
        sys.executable, str(KERNEL), "init", "--box", str(box),
        "--from", f"mine={folder}", "--from", f"other={tmp_path / 'other'}",
        "--key", str(tmp_path / "k.key"),
    ]  # fmt: skip
    assert subprocess.run(init, capture_output=True).returncode == 0
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        "Moab Rally.",
    )
    doc, _ = ask(folder, qs, "--now", "2026-12-09", "--box", str(box))
    assert doc["groups"][2]["rows"] == [
        {"where": "other/moab.txt:1", "what": "Moab Rally in the red rock canyons"}
    ]


def test_a_long_answer_is_quoted_short_and_whole_in_its_file(tmp_path):
    folder, qs = setup(tmp_path)
    said = "word " * 100
    run(
        "answer",
        "--to",
        str(folder),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        said,
    )
    doc, _ = ask(folder, qs, "--now", "2026-12-09")
    quoted = doc["groups"][1]["rows"][0]["what"]
    assert len(quoted) == 200 and quoted == ("word " * 40)[:199].rstrip() + "…"
    short = "word " * 39 + "word!"  # exactly 200 characters, quoted as it is
    assert len(short) == 200
    folder2 = tmp_path / "two"
    folder2.mkdir()
    run(
        "answer",
        "--to",
        str(folder2),
        "--questions",
        str(qs),
        "--now",
        "2026-12-02",
        "--text",
        short,
    )
    doc, _ = ask(folder2, qs, "--now", "2026-12-09")
    assert doc["groups"][1]["rows"][0]["what"] == short
    kept = (folder / "2026-12-02-what-rally-was-your-first-one.md").read_text()
    assert kept.endswith(said.strip() + "\n")
