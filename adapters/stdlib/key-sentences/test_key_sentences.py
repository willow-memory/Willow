"""key-sentences: the sentences the rest lean on, scored by the words they
share; nothing stands out when nothing is shared, never a pick at random."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location(
    "key_sentences", HERE / "key_sentences.py"
)
ks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ks)
NOW = ["--now", "2026-12-19T00:00:00Z"]

KERNEL_NOTES = (
    "# The kernel\n"
    "\n"
    "The kernel ranks passages by content words.\n"
    "A passage is served only when it holds half the question's words.\n"
    "Add-ons use the kernel and never change it.\n"
    "\n"
    "The seal is the person's own act. Bananas are yellow fruit.\n"
)


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def box(tmp_path: Path, files: dict) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir(parents=True)
    for name, text in files.items():
        p = pile / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    b = tmp_path / "box"
    run(str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
        "--key", str(tmp_path / "k"), *NOW)  # fmt: skip
    return b


def ask(b: Path, *more: str) -> subprocess.CompletedProcess:
    return run(str(HERE / "key_sentences.py"), "--box", str(b), *more)


def test_the_sentence_the_others_share_words_with_stands_out(tmp_path):
    b = box(tmp_path, {"notes/kernel.md": KERNEL_NOTES})
    got = ask(b)
    assert got.returncode == 0
    assert got.stdout.splitlines() == [
        "key-sentences: populated, 1 of 5 sentences stands out, in 1 file",
        "  notes/kernel.md:3  The kernel ranks passages by content words.",
    ]
    doc = json.loads(ask(b, "--json").stdout)
    assert doc == {"addon": "key-sentences", "state": "populated",
                   "said": "1 of 5 sentences stands out, in 1 file",
                   "groups": [{"name": None, "rows": [{"where": "notes/kernel.md:3",
                               "what": "The kernel ranks passages by content words."}]}]}  # fmt: skip


def test_sentences_sharing_no_word_give_nothing_never_a_pick(tmp_path):
    b = box(tmp_path, {"day.txt": "Tom planted beans today. Ann painted the red fence.\n"
                                  "Joe fixed old bikes. My cat sleeps all day.\n"})  # fmt: skip
    got = ask(b)
    assert got.returncode == 0
    assert got.stdout == (
        "key-sentences: empty, nothing stands out: "
        "none of 4 sentences shares a word with another\n"
    )


def test_short_lines_are_too_short_to_count(tmp_path):
    got = ask(box(tmp_path, {"cats.txt": "Cats purr. Rain falls. Trains run.\n"}))
    assert got.returncode == 0
    assert "fewer than two sentences of three words or more" in got.stdout


def test_sentences_alike_give_nothing_either(tmp_path):
    two = "Red apples grow on tall trees.\nTall trees grow red apples.\n"
    got = ask(box(tmp_path, {"apples.txt": two}))
    assert got.returncode == 0
    assert got.stdout == (
        "key-sentences: empty, nothing stands out: each of 2 sentences "
        "leans on the others as much as they lean on it\n"
    )


def test_a_sentence_said_again_is_shown_once_with_its_times(tmp_path):
    again = (
        KERNEL_NOTES + "The kernel never changes.\n" * 2 + "the kernel never CHANGES!\n"
    )
    got = ask(box(tmp_path, {"k.md": again}), "--top", "9")
    assert got.stdout.splitlines() == [
        "key-sentences: populated, 3 of 6 sentences stand out, in 1 file",
        "  k.md:8  The kernel never changes.  (3 times)",
        "  k.md:3  The kernel ranks passages by content words.",
        "  k.md:5  Add-ons use the kernel and never change it.",
    ]


def test_ties_go_to_the_first_file_and_line(tmp_path):
    b = box(tmp_path, {
        "b.txt": "Roses tulips lilies.\nRoses smell nice.\nTulips bloom early.\n",
        "a.txt": "Apples pears plums.\nApples taste sweet.\nPears grow tall.\n",
    })  # fmt: skip
    got = ask(b, "--top", "9").stdout.splitlines()
    assert got == [
        "key-sentences: populated, 2 of 6 sentences stand out, in 2 files",
        "  a.txt:1  Apples pears plums.",
        "  b.txt:1  Roses tulips lilies.",
    ]
    assert ask(b, "--top", "1").stdout.splitlines()[1:] == [
        "  a.txt:1  Apples pears plums."
    ]


def test_top_keeps_the_best_first(tmp_path):
    garden = (
        "Tomatoes need sun, water and a stake.\n"
        "Water the tomatoes in the morning sun.\n"
        "A stake keeps tomatoes off the wet soil.\n"
        "Wet soil rots the roots of tomatoes.\n"
        "Beans climb a stake in full sun.\n"
        "Beans and tomatoes share the morning water.\n"
        "Roots want water, not wet soil.\n"
    )
    b = box(tmp_path, {"garden.txt": garden})
    every = json.loads(ask(b, "--top", "50", "--json").stdout)["groups"][0]["rows"]
    two = json.loads(ask(b, "--top", "2", "--json").stdout)["groups"][0]["rows"]
    assert len(every) > 2 and two == every[:2]


def test_a_sentence_ends_with_its_stop_and_what_never_ends_is_left_out():
    text = (
        "The first one runs\non to here. A second never\n\n"
        "- an item that ends.\n- another item without a stop\n# A heading here\n"
        'He said "the end." She left!\n'
    )
    got = [
        (s["line"], s["text"])
        for s in ks.sentences([{"path": "p", "line": 10, "text": text}])
    ]
    assert got == [(10, "The first one runs on to here."),
                   (13, "- an item that ends."),
                   (16, 'He said "the end."'), (16, "She left!")]  # fmt: skip


def test_records_are_not_sentences():
    rows = "".join(
        f"2024-06-{d:02},Gideon Inchley,tuning,135.00\n" for d in range(1, 9)
    )
    chat = "28/10/2025, 8:41 pm - Bernie: not home for tea\n" * 3
    long = "".join(f"word{n} runs on\n" for n in range(ks.RUN_ON)) + "and ends.\n"
    pile = [{"path": "a.csv", "line": 1, "text": rows + "\nThen a sentence here.\n"},
            {"path": "c.txt", "line": 1, "text": chat},
            {"path": "l.txt", "line": 1, "text": long}]  # fmt: skip
    assert [s["text"] for s in ks.sentences(pile)] == ["Then a sentence here."]
    short = "".join(f"word{n} runs on\n" for n in range(ks.RUN_ON - 1)) + "and ends.\n"
    assert len(ks.sentences([{"path": "s", "line": 1, "text": short}])) == 1


def test_code_blocks_and_tables_are_not_sentences_even_across_passages():
    pile = [
        {"path": "t.md", "line": 1, "text": "Plain words about tomatoes here.\n```\n$ python run.py"},
        {"path": "t.md", "line": 4, "text": "$ more code about tomatoes here\n```\n| a | b |"},
        {"path": "u.md", "line": 1, "text": "Tomatoes like sun and water."},
    ]  # fmt: skip
    got = [s["text"] for s in ks.sentences(pile)]
    assert got == ["Plain words about tomatoes here.", "Tomatoes like sun and water."]


def test_file_reads_one_file_and_a_missing_one_is_refused(tmp_path):
    b = box(tmp_path, {"notes/kernel.md": KERNEL_NOTES, "day.txt": "Bees hum.\n"})
    got = ask(b, "--file", "notes/kernel.md")
    assert got.returncode == 0 and "notes/kernel.md:3" in got.stdout
    got = ask(b, "--file", "nope.md")
    assert got.returncode == 2 and "nope.md" in got.stderr


def test_too_many_sentences_ask_for_a_file(tmp_path, monkeypatch):
    b = box(tmp_path, {"notes/kernel.md": KERNEL_NOTES})
    monkeypatch.setattr(ks, "MOST", 2)
    monkeypatch.setattr(sys, "argv", ["key_sentences.py", "--box", str(b)])
    assert ks.main(["--box", str(b)]) == 42


def test_a_long_sentence_is_cut_where_it_is_shown():
    s = {"text": "word " * 100, "times": 1}
    assert len(ks.shown(s)) == 160 and ks.shown(s).endswith("…")


def test_a_bad_command_line_is_refused_and_names_the_script(tmp_path):
    for argv in ([], ["--top", "3"], ["--box"], ["--box", str(tmp_path), "--top", "0"],
                 ["--box", str(tmp_path), "--wat"], ["--box", str(tmp_path)]):  # fmt: skip
        got = run(str(HERE / "key_sentences.py"), *argv)
        assert got.returncode == 2, argv
        assert "key_sentences.py" in got.stderr or "not a kernel box" in got.stderr
