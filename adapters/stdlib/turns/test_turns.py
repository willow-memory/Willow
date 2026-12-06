"""turns's tests: transcripts in the shapes the tools write, each turn one
line by time and speaker, the speakers named by --as or by the questions
they asked, never guessed, and a speaker's words alone. The interviews here
are made up."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import turns  # noqa: E402

WHISPERX = (
    "[SPEAKER_00]: Where were you born, and who raised you?\n"
    "[SPEAKER_01]: In Cedar Grove. My gran raised me,\n"
    "mostly, after the flood.\n"
    "[SPEAKER_00]: What do you remember of the flood?\n"
    "[SPEAKER_01]: The water came up to the porch.\n"
)
STAMPED = (
    "[00:00:04] Interviewer: Where were you born?\n"
    "[00:00:09] Hazel Acorn: In Cedar Grove.\n"
    "[00:14:22] Interviewer: And the flood?\n"
    "[1:02:03.5] Hazel Acorn: Up to the porch.\n"
)
OTTER = (
    "Speaker 1  0:05\n"
    "Where were you born?\n"
    "\n"
    "Speaker 2  0:09\n"
    "In Cedar Grove.\n"
    "\n"
    "Speaker 1  1:15\n"
    "And the flood?\n"
)
QUESTIONS = (
    "# the curator's sealed list\n"
    "every: 0\n"
    "Where were you born, and who raised you?\n"
    "then: What do you remember of the flood?\n"
)


def run(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "turns.py"), *map(str, args)],
        capture_output=True,
        text=True,
    )


def folder(tmp: Path, files: dict[str, str]) -> Path:
    d = tmp / "in"
    for name, text in files.items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(text, encoding="utf-8")
    return d


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = subprocess.run(
        [sys.executable, str(HERE / "turns.py")], capture_output=True, text=True
    )
    assert got.returncode == 2 and "turns.py" in got.stderr


def test_each_shape_a_turn_a_line_with_its_time_and_place(tmp_path):
    d = folder(
        tmp_path, {"wx.txt": WHISPERX, "a/stamped.txt": STAMPED, "otter.txt": OTTER}
    )
    got = run("mirror", "--from", d, "--to", tmp_path / "m")
    assert got.returncode == 0 and "wrote 3 files" in got.stdout, got.stderr
    m = tmp_path / "m"
    assert (m / "wx.txt.txt").read_text().splitlines() == [
        "SPEAKER_00: Where were you born, and who raised you?",
        "SPEAKER_01: In Cedar Grove. My gran raised me, mostly, after the flood.",
        "SPEAKER_00: What do you remember of the flood?",
        "SPEAKER_01: The water came up to the porch.",
    ]
    assert (m / "a" / "stamped.txt.txt").read_text().splitlines() == [
        "00:00:04  Interviewer: Where were you born?",
        "00:00:09  Hazel Acorn: In Cedar Grove.",
        "00:14:22  Interviewer: And the flood?",
        "01:02:03  Hazel Acorn: Up to the porch.",
    ]
    assert (m / "otter.txt.txt").read_text().splitlines() == [
        "00:00:05  Speaker 1: Where were you born?",
        "00:00:09  Speaker 2: In Cedar Grove.",
        "00:01:15  Speaker 1: And the flood?",
    ]
    places = json.loads((m / ".places" / "wx.txt.txt.json").read_text())
    assert places == {"source": "wx.txt", "places": {"1": "line 1", "2": "lines 2-3",
                                                     "3": "line 4", "4": "line 5"}}  # fmt: skip


def test_the_questions_say_who_asked_them_and_the_other_is_the_narrator(tmp_path):
    d = folder(tmp_path, {"wx.txt": WHISPERX})
    q = tmp_path / "questions.txt"
    q.write_text(QUESTIONS)
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--questions", q)
    assert got.returncode == 0, got.stderr
    assert (
        "wx.txt: SPEAKER_00 is Interviewer, who asked 2 of the 2 questions"
        in got.stdout
    )
    assert (tmp_path / "m" / "wx.txt.txt").read_text().splitlines()[:2] == [
        "Interviewer: Where were you born, and who raised you?",
        "Narrator: In Cedar Grove. My gran raised me, mostly, after the flood.",
    ]


def test_as_names_win_and_only_keeps_one_speaker_s_words(tmp_path):
    d = folder(tmp_path, {"wx.txt": WHISPERX})
    q = tmp_path / "questions.txt"
    q.write_text(QUESTIONS)
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--questions", q,
              "--as", "SPEAKER_01=Hazel Acorn", "--only", "Hazel Acorn")  # fmt: skip
    assert got.returncode == 0, got.stderr
    assert (tmp_path / "m" / "wx.txt.txt").read_text().splitlines() == [
        "Hazel Acorn: In Cedar Grove. My gran raised me, mostly, after the flood.",
        "Hazel Acorn: The water came up to the porch.",
    ]
    places = json.loads((tmp_path / "m" / ".places" / "wx.txt.txt.json").read_text())
    assert places["places"] == {"1": "lines 2-3", "2": "line 5"}
    got = run("mirror", "--from", d, "--to", tmp_path / "n", "--only", "Nobody")
    assert got.returncode == 42 and "skipped 1" in got.stdout


def test_who_asked_is_never_guessed(tmp_path):
    d = folder(tmp_path, {"wx.txt": WHISPERX})
    q = tmp_path / "q.txt"
    q.write_text("What was your first scooter?\n")
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--questions", q)
    assert "left as written: no speaker asked a question on the list" in got.stdout
    assert (tmp_path / "m" / "wx.txt.txt").read_text().startswith("SPEAKER_00: ")
    both = (
        "A: Where were you born?\nB: Cedar Grove. Who raised you?\nA: Gran.\nB: Yes.\n"
    )
    d2 = folder(tmp_path / "two", {"t.txt": both})
    q.write_text("Where were you born?\nWho raised you?\n")
    got = run("mirror", "--from", d2, "--to", tmp_path / "m2", "--questions", q)
    assert "left as written: A and B asked as many questions on the list" in got.stdout


def test_what_isnt_a_transcript_is_skipped(tmp_path):
    d = folder(tmp_path, {
        "notes.txt": "Shopping list\nMilk: two pints\nBread: one\n",
        "one.txt": "Narrator: I was born in 1931.\n",
        "label-first.txt": "Note: this is a draft\nNote: and so is this\n",
        "bad.txt": "",
    })  # fmt: skip
    (d / "bad.txt").write_bytes(b"\xff\xfe\x00bad")
    (d / ".hidden.txt").write_text(WHISPERX)
    (d / "wx.md").write_text(WHISPERX)
    got = run("mirror", "--from", d, "--to", tmp_path / "m")
    assert (
        got.returncode == 0
        and "wrote 1 files" in got.stdout
        and "skipped 3" in got.stdout
    )
    assert (tmp_path / "m" / "label-first.txt.txt").exists()
    assert not (tmp_path / "m" / "notes.txt.txt").exists()


def test_refusals(tmp_path):
    d = folder(tmp_path, {"wx.txt": WHISPERX})
    for args in (["mirror"], ["mirror", "--from", d], ["copy", "--from", d, "--to", "x"],
                 ["mirror", "--from", d, "--to", tmp_path / "m", "--speaker", "x"]):  # fmt: skip
        got = run(*args)
        assert got.returncode == 2 and "usage" in got.stderr, args
    assert (
        "not a folder" in run("mirror", "--from", tmp_path / "no", "--to", "x").stderr
    )
    got = run("mirror", "--from", d, "--to", d / "m")
    assert got.returncode == 2 and "inside one another" in got.stderr
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--as", "SPEAKER_00")
    assert got.returncode == 2 and "LABEL=NAME" in got.stderr
    empty = tmp_path / "q.txt"
    empty.write_text("# nothing\nevery: 0\n")
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--questions", empty)
    assert got.returncode == 2 and "no question" in got.stderr
    got = run(
        "mirror", "--from", d, "--to", tmp_path / "m", "--questions", tmp_path / "x"
    )
    assert got.returncode == 2 and "could not be read" in got.stderr
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--only", " ")
    assert got.returncode == 2 and "--only" in got.stderr


def test_the_same_folder_gives_the_same_bytes(tmp_path):
    d = folder(tmp_path, {"wx.txt": WHISPERX})
    run("mirror", "--from", d, "--to", tmp_path / "a")
    run("mirror", "--from", d, "--to", tmp_path / "b")
    assert (tmp_path / "a" / "wx.txt.txt").read_bytes() == (
        tmp_path / "b" / "wx.txt.txt"
    ).read_bytes()


def test_the_pieces():
    assert turns.clock("0:05") == "00:00:05" and turns.clock("14:22") == "00:14:22"
    assert turns.clock("1:02:03,250") == "01:02:03" and turns.clock(None) == ""
    assert turns.asks("So where were you born, then?", "Where were you born?")
    assert not turns.asks("I was in Lincoln.", "Where were you born?")
    assert not turns.asks(
        "After the flood, I remember.", "What do you remember of the flood?"
    )
    # half the question's content words asks it; one fewer doesn't
    four = "Tell me about the ferry, the bridge and the mill?"
    assert turns.asks("The ferry, and the mill?", four)
    assert not turns.asks("The ferry?", four)
    assert not turns.asks("The ferry?", "Tell me about the ferry and the bridge?")
    assert turns.asks("The flood?", "What do you remember of the flood?")
    assert turns.asked("# x\nevery: 1\nA?\nthen: B?\n\n") == ["A?", "B?"]
    assert turns.names_of(" S0 = Ann ; S1=Bo ") == {"S0": "Ann", "S1": "Bo"}
    assert turns.names_of("S0=") is None and turns.names_of("") == {}
