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


#: an archive's typed transcript, in the shape the public ones have: a
#: title block, page numbers between turns, a running head and foot on each
#: page, a typo in a label, and a long answer quoting a question
ARCHIVE = (
    "Oral History Interview with\nHazel Acorn\nCedar Grove, Nebraska\n"
    "June 12, 1973\nby Tobias Fenn\n"
    "[1]\n"
    "FENN: Mrs. Acorn, would you tell us where and when you were born?\n"
    "ACORN: In Cedar Grove, in 1902.\n"
    "FENN: And who raised you?\n"
    "ACORN: My gran.\n"
    "Cedar Grove Oral History  Hazel Acorn\n"
    "12 June 1973  1\n"
    "== page 2\n"
    "Cedar Grove Oral History  Hazel Acorn\n"
    "ENN: What do you remember of the flood?\n"
    "ACORN: The water came up to the porch. "
    + "We carried the chickens up the stairs, one under each arm. "
    * 12
    + "\n[2]\n"
    "My brother asked, where were you born? He never could remember.\n"
    "12 June 1973  2\n"
    "Cedar Grove Oral History  Hazel Acorn\n"
    "FENN: Thank you.\n"
    "12 June 1973  3\n"
)


def test_an_archive_transcript_its_title_and_pages_passed_over(tmp_path):
    d = folder(tmp_path, {"acorn.txt": ARCHIVE})
    q = tmp_path / "q.txt"
    q.write_text("Where were you born?\nWho raised you?\n")
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--questions", q)
    assert got.returncode == 0, got.stderr
    assert got.stdout.splitlines()[:2] == [
        "acorn.txt: FENN is Interviewer, who asked 2 of the 2 questions",
        'acorn.txt: ENN may be FENN: --as "ENN=FENN"',
    ]
    lines = (tmp_path / "m" / "acorn.txt.txt").read_text().splitlines()
    assert lines[:4] == [
        "Interviewer: Mrs. Acorn, would you tell us where and when you were born?",
        "ACORN: In Cedar Grove, in 1902.",
        "Interviewer: And who raised you?",
        "ACORN: My gran.",
    ], "no Narrator: ENN is a third speaker until --as joins it"
    text = "\n".join(lines)
    assert "Oral History" not in text and "page" not in text and "1973" not in text
    assert "[1]" not in text and "[2]" not in text
    # the long answer: cut at its sentences, every line the kernel reads whole
    long = [ln for ln in lines if ln.startswith("ACORN: ") and "chickens" in ln]
    assert len(long) == 2 and all(len(ln) <= 500 for ln in lines)
    assert all(ln.endswith(("arm.", "remember.")) for ln in long)
    places = json.loads((tmp_path / "m" / ".places" / "acorn.txt.txt.json").read_text())
    assert places["places"]["1"] == "line 7"
    assert [places["places"][str(i + 1)] for i, ln in enumerate(lines) if ln in long] == [
        "line 16", "lines 16-18"]  # fmt: skip


def test_as_joins_a_typo_to_its_label_and_the_narrator_is_named(tmp_path):
    d = folder(tmp_path, {"acorn.txt": ARCHIVE})
    q = tmp_path / "q.txt"
    q.write_text("Where were you born?\nWho raised you?\n")
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--questions", q,
              "--as", "ENN=FENN; ACORN=Hazel Acorn", "--only", "Hazel Acorn")  # fmt: skip
    assert got.returncode == 0 and "may be" not in got.stdout, got.stdout
    lines = (tmp_path / "m" / "acorn.txt.txt").read_text().splitlines()
    assert lines[:2] == [
        "Hazel Acorn: In Cedar Grove, in 1902.",
        "Hazel Acorn: My gran.",
    ]
    assert not any("flood" in ln or "Thank you" in ln for ln in lines)
    got = run("mirror", "--from", d, "--to", tmp_path / "n", "--questions", q,
              "--as", "ENN=FENN")  # fmt: skip
    assert "ACORN: " not in (tmp_path / "n" / "acorn.txt.txt").read_text()
    assert (
        "Narrator: The water came up" in (tmp_path / "n" / "acorn.txt.txt").read_text()
    )


def test_why_a_file_is_skipped_is_said(tmp_path):
    d = folder(tmp_path, {
        "prose.txt": "".join(f"A line of a story, {i}.\n" for i in range(25)) + WHISPERX,
        "list.txt": "Shopping\nMilk: two pints\nBread: one\nMilk: again\n",
        "one.txt": "Narrator: I was born in 1931.\n",
        "blank.txt": "\n\n[1]\n",
    })  # fmt: skip
    got = run("mirror", "--from", d, "--to", tmp_path / "m", "--only", "Nobody")
    assert got.stdout.splitlines() == [
        "skipped blank.txt: no speaker turns in it",
        "skipped list.txt: no two speakers with two turns each",
        "skipped one.txt: no speaker with two turns",
        "skipped prose.txt: its first lines aren't speaker turns",
        "wrote 0 files to " + str(tmp_path / "m") + "; skipped 4",
    ]
    d2 = folder(tmp_path / "b", {"wx.txt": WHISPERX})
    got = run("mirror", "--from", d2, "--to", tmp_path / "n", "--only", "Nobody")
    assert "skipped wx.txt: Nobody never speaks in it" in got.stdout


def test_a_typo_is_said_only_beside_a_label_met_more_and_never_a_tool_s():
    def said(*labels):
        return turns.typos([{"label": x} for x in labels])

    assert said(*["JOHNSON"] * 3, "OHNSON") == [("OHNSON", "JOHNSON")]
    assert said(*["JOHNSON"] * 2, "OHNSON") == [], "two turns isn't more than FEW"
    assert said(*["MCKINZIE"] * 3, "IACKINZIE", "RICHARD D. MCKINZIE") == [
        ("IACKINZIE", "MCKINZIE"), ("RICHARD D. MCKINZIE", "MCKINZIE")]  # fmt: skip
    assert said(*["ANN"] * 3, "DAN") == [], "two letters apart is two names, short"
    assert said(*["ANN"] * 3, "AN") == [("AN", "ANN")]
    assert said(*["Speaker 1"] * 5, "Speaker 2") == []
    assert said(*["FENN"] * 3, "Fenn") == [("Fenn", "FENN")]
    assert said(*["FENN"] * 3, "ACORN", "ACORN") == []
    assert turns.apart("kitten", "sitting") == 3 and turns.apart("", "ab") == 2


def test_a_long_answer_quoting_a_question_asks_nothing():
    answer = ("I was out at the mill. My brother asked, where were you? "
              "I said nowhere. Then the flood came and we were born again.")  # fmt: skip
    assert not turns.asks(answer, "Where were you born?")
    assert turns.asks("Thanks. And where were you born?", "Where were you born?")
    assert not turns.asks("Where were you born. I wonder?", "Where were you born?")


def test_pieces_cut_between_sentences_then_words():
    t = {"said": [(1, "One two. Three"), (2, "four five six."), (3, "Seven.")]}
    assert turns.pieces(t, 100) == [("One two. Three four five six. Seven.", 1, 3)]
    assert turns.pieces(t, 25) == [("One two.", 1, 1), ("Three four five six.", 1, 2),
                                   ("Seven.", 3, 3)]  # fmt: skip
    assert turns.pieces(t, 12) == [("One two.", 1, 1), ("Three four", 1, 2),
                                   ("five six.", 2, 2), ("Seven.", 3, 3)]  # fmt: skip
    assert turns.pieces({"said": [(4, "no end here")]}, 100) == [("no end here", 4, 4)]
    assert turns.pieces({"said": [(1, '"Yes." Then')]}, 6) == [('"Yes."', 1, 1),
                                                               ("Then", 1, 1)]  # fmt: skip


#: a press conference as a president's papers print it: an editor's number
#: before a reporter's question, labels ending in a full stop
PRESS = (
    "The President's News Conference\nMay 4, 1950\n"
    "THE PRESIDENT. Please be seated, gentlemen.\n"
    "[1.] Q. Mr. President, will you go west this summer?\n"
    "THE PRESIDENT. OK. Then I will tell you: I don't know.\n"
    "[2.] Q. Mr. President, and the treaty?\n"
    "THE PRESIDENT. No comment.\n"
    "Reporter: Thank you, Mr. President.\n"
)
#: a court reporter's transcript, read out of its PDF: a cover page of
#: fields, the page's line numbers and mark, headings in capitals, and an
#: index of words at the back
COURT = (
    "Pages: 1 through 9\nPlace: Washington, D.C.\nDate: April 15, 2024\n"
    "1\n2\nOfficial\n"
    "CHIEF JUSTICE ROBERTS: We will hear argument first this morning.\n"
    "Ms. Fenn.\nORAL ARGUMENT OF HAZEL FENN\nON BEHALF OF THE PETITIONER\n"
    "MS. FENN: Mr. Chief Justice, and may it please the Court:\n"
    "3\nOfficial\nThe statute reaches the gift.\n"
    "JUSTICE ACORN: Why the gift?\n4\nOfficial\n"
    "MS. FENN: Because it says so, in 1965 and 1966.\n"
    "JUSTICE ACORN: And the bribe?\nMS. FENN: The bribe too.\n"
    "CHIEF JUSTICE ROBERTS: Thank you, counsel.\n"
    "Official\nactus [1] 50:3 add [3] 6:21 7:16 97:9\nsuper-rich [1] 57:22\n"
    "gift [2] 3:4,9 4:1\n"
)


def test_a_press_conference_its_labels_ending_in_a_full_stop(tmp_path):
    d = folder(tmp_path, {"press.txt": PRESS})
    got = run("mirror", "--from", d, "--to", tmp_path / "m")
    assert got.returncode == 0, got.stdout + got.stderr
    assert (tmp_path / "m" / "press.txt.txt").read_text().splitlines() == [
        "THE PRESIDENT: Please be seated, gentlemen.",
        "Q: Mr. President, will you go west this summer?",
        "THE PRESIDENT: OK. Then I will tell you: I don't know.",
        "Q: Mr. President, and the treaty?",
        "THE PRESIDENT: No comment. Reporter: Thank you, Mr. President.",
    ], "a file written with full stops reads them; its one colon is words"


def test_in_a_file_written_with_colons_ok_then_is_no_speaker(tmp_path):
    talk = WHISPERX + "[SPEAKER_01]: Yes.\nOK. Then we went.\nOK. And came back.\n"
    d = folder(tmp_path, {"wx.txt": talk})
    run("mirror", "--from", d, "--to", tmp_path / "m")
    assert (tmp_path / "m" / "wx.txt.txt").read_text().splitlines()[-1] == (
        "SPEAKER_01: Yes. OK. Then we went. OK. And came back."
    )


def test_a_court_transcript_its_cover_its_page_marks_and_its_index(tmp_path):
    d = folder(tmp_path, {"court.txt": COURT})
    got = run("mirror", "--from", d, "--to", tmp_path / "m")
    assert got.returncode == 0, got.stdout + got.stderr
    assert "court.txt: passed over the opening: Pages, Place, Date" in got.stdout
    assert (tmp_path / "m" / "court.txt.txt").read_text().splitlines() == [
        "CHIEF JUSTICE ROBERTS: We will hear argument first this morning. Ms. Fenn.",
        "MS. FENN: Mr. Chief Justice, and may it please the Court: The statute reaches the gift.",
        "JUSTICE ACORN: Why the gift?",
        "MS. FENN: Because it says so, in 1965 and 1966.",
        "JUSTICE ACORN: And the bribe?",
        "MS. FENN: The bribe too.",
        "CHIEF JUSTICE ROBERTS: Thank you, counsel.",
    ]


def test_in_capitals_throughout_no_line_is_taken_for_a_heading(tmp_path):
    typed = ("INT: WHERE WERE YOU BORN?\nJM: IN CEDAR GROVE,\nNEAR THE MILL.\n"
             "INT: AND THE FLOOD?\nJM: UP TO THE PORCH.\n")  # fmt: skip
    d = folder(tmp_path, {"typed.txt": typed})
    run("mirror", "--from", d, "--to", tmp_path / "m")
    assert (
        "JM: IN CEDAR GROVE, NEAR THE MILL."
        in (tmp_path / "m" / "typed.txt.txt").read_text()
    )


def test_the_opening_keeps_a_speaker_s_full_name(tmp_path):
    talk = ("RICHARD FENN: Mr. Acorn, where were you born?\n"
            "HAZEL ACORN: In Cedar Grove.\n" + "FENN: And then?\nACORN: Then the mill.\n" * 3)  # fmt: skip
    d = folder(tmp_path, {"t.txt": talk})
    got = run("mirror", "--from", d, "--to", tmp_path / "m")
    assert "passed over" not in got.stdout
    lines = (tmp_path / "m" / "t.txt.txt").read_text().splitlines()
    assert lines[:2] == ["RICHARD FENN: Mr. Acorn, where were you born?",
                         "HAZEL ACORN: In Cedar Grove."]  # fmt: skip


def test_a_title_or_an_initial_ends_no_sentence():
    t = {"said": [(1, "Ask Mr. Fenn. Ask Dr. S. Acorn. Yes.")]}
    assert turns.pieces(t, 20) == [("Ask Mr. Fenn.", 1, 1), ("Ask Dr. S. Acorn.", 1, 1),
                                   ("Yes.", 1, 1)]  # fmt: skip
    assert turns.index_line("super-rich [1] 57:22")
    assert turns.index_line("add [3] 6:21 7:16,18,")
    assert not turns.index_line("In 1965, 1966 and 1967 we went west.")
    assert not turns.index_line("We left at 10:30 that night.")


def test_what_it_writes_fits_the_kernel_in_lines_and_parts(tmp_path, monkeypatch):
    long = " ".join(f"word{i}" for i in range(200))
    got = turns.wrap(long)
    assert all(len(p) <= turns.kernel.MAX_CHUNK for p in got)
    assert " ".join(got).split() == long.split(), "broken at spaces, nothing lost"
    assert turns.wrap("x" * 30, 10) == ["x" * 10] * 3
    text = "".join(f"Kit: turn {i} has a few words in it.\n" for i in range(1, 41))
    places = {str(i): f"00:{i:02d}" for i in range(1, 41)}
    parts = turns.fit(text, places, limit=300)
    assert len(parts) > 3 and all(len(p.encode()) <= 300 for p, _ in parts)
    assert "".join(p for p, _ in parts) == text
    assert parts[1][1]["1"] == "00:" + parts[1][0].split()[2].zfill(2)
    spaced = "\n\n".join(f"passage {i} has some words in it" for i in range(40))
    got = [p for p, _ in turns.fit(spaced + "\n", limit=300)]
    assert len(got) > 3 and all(len(p.encode()) <= 300 for p in got)
    assert not any(p.startswith("\n") for p in got), "no part opens on a blank line"
    assert not any(p.endswith("\n\n") for p in got), "nor ends on one"
    # called as its mirror is, so CI's guard holds the write to its --to
    monkeypatch.setattr(sys, "argv", ["turns.py", "mirror", "--to", str(tmp_path)])
    turns.write_parts(tmp_path, "a/talk.txt", text * 800, places)
    assert (tmp_path / "a" / "talk.txt.part2.txt").is_file()
    assert (tmp_path / ".places" / "a" / "talk.txt.part2.txt.json").is_file()
    turns.write_parts(tmp_path, "a/talk.txt", text, places)
    assert not (tmp_path / "a" / "talk.txt.part2.txt").exists(), "a stale part goes"
    assert not (tmp_path / ".places" / "a" / "talk.txt.part2.txt.json").exists()
    assert (tmp_path / "a" / "talk.txt.txt").read_text() == text


def test_a_mirror_that_cant_be_written_is_refused_not_skipped(tmp_path):
    d = folder(tmp_path, {"wx.txt": WHISPERX})
    (tmp_path / "m" / "wx.txt.txt").mkdir(parents=True)  # a folder in the way
    got = run("mirror", "--from", d, "--to", tmp_path / "m")
    assert got.returncode == 2 and "Traceback" not in got.stderr
    assert "refused: the mirror could not be written" in got.stderr
    assert "wx.txt.txt" in got.stderr and "skipped" not in got.stdout
