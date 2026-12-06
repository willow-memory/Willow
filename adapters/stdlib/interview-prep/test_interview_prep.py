"""interview-prep's tests: questions drawn from a curator's folder, put to
the curator's seal, the sheet only from a sealed list, and the sealed list
in memoir's own form. The keys here are the tests' own."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
NARRATOR = "Hazel Acorn"


def run(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "interview_prep.py"), *map(str, args)],
        capture_output=True,
        text=True,
    )


def kernel(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *map(str, args)], capture_output=True, text=True
    )


def folder(tmp: Path) -> Path:
    """A curator's folder before Hazel's interview: two papers that differ
    on a day, a photo and a tape, and Hazel named in both papers."""
    d = tmp / "gathered"
    (d / "letters").mkdir(parents=True)
    (d / "media").mkdir()
    (d / "letters" / "flood.md").write_text(
        "# The flood\n\n"
        "Dear Hazel, the creek flooded the low field. Tobias came up from Seward, NE "
        "with the wagon.\n"
        "Tobias said the bridge at Milford, NE went out on 1931-06-02.\n"
        "Hazel said the water came up to the porch.\n"
    )
    (d / "letters" / "clipping.md").write_text(
        "# Seward Independent\n\n"
        "The bridge at Milford went out on 1931-06-09, after three days of rain.\n"
        "Mrs. Hazel Acorn of Seward thanked her neighbours.\n"
    )
    (d / "media" / "picnic.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00")
    (d / "media" / "side-a.mp3").write_bytes(b"ID3\x03\x00\x00\x00\x00")
    return d


def boxed(tmp: Path, d: Path | None = None) -> Path:
    box = tmp / "box"
    got = kernel("init", "--box", box, "--from", f"gathered={d or folder(tmp)}",
                 "--key", tmp / "t.key")  # fmt: skip
    assert got.returncode == 0, got.stderr
    return box


def asked(text: str) -> list[str]:
    return [
        ln
        for ln in text.splitlines()
        if ln and not ln.startswith("#") and not ln.startswith("every:")
    ]


def proposed(box: Path, *more: object) -> str:
    got = run("propose", "--box", box, "--narrator", NARRATOR, *more)
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "interview_prep.py" in got.stderr
    for argv in (
        ("draft", "--box"),
        ("draft", "--narrator", NARRATOR),
        ("sheet", "--box", "x", "--narrator", NARRATOR),
        ("list", "--box", "x", "--narrator", NARRATOR),
        ("ask", "--box", "x"),
    ):
        got = run(*argv)
        assert got.returncode == 2 and got.stderr.startswith("usage:"), argv


def test_the_draft_asks_about_what_the_folder_holds_in_memoir_s_form(tmp_path):
    box = boxed(tmp_path)
    got = run("draft", "--box", box, "--narrator", NARRATOR)
    assert got.returncode == 0, got.stderr
    text = got.stdout
    assert text.startswith(f"# Questions for {NARRATOR}'s interview")
    assert "\nevery: 0\n" in text, "a sitting asks one after another"
    qs = asked(text)
    assert qs == [
        "Tell me about this photo, gathered/media/picnic.jpg: who is in it, where, and when?",
        "Tell me about this recording, gathered/media/side-a.mp3: who is speaking, where, and when?",
        "What do you remember of Seward?",
        "What do you remember of Milford?",
        "What can you tell me about Tobias?",
        "One paper gives 1931-06-09 and another 1931-06-02 (The bridge at Milford went "
        "out on 1931-06-09, after three d…): which is right, or are both?",
    ], qs
    # each question names where it came from, on the # line above it
    lines = text.splitlines()
    for q in qs:
        above = lines[lines.index(q) - 1]
        assert above.startswith("# from: gathered/"), (q, above)
    assert "# from: gathered/letters/clipping.md:3, gathered/letters/flood.md:4" in text


def test_the_narrator_is_never_asked_about_themself(tmp_path):
    text = run("draft", "--box", boxed(tmp_path), "--narrator", NARRATOR).stdout
    assert "Hazel" not in "\n".join(asked(text))
    # another narrator's draft from the same folder asks about Hazel
    got = run("draft", "--box", tmp_path / "box", "--narrator", "Tobias Fenn")
    assert "What can you tell me about Hazel?" in got.stdout
    assert "Tobias?" not in got.stdout


def test_a_folder_with_nothing_to_ask_about_says_so(tmp_path):
    d = tmp_path / "gathered"
    d.mkdir()
    (d / "note.md").write_text("nothing much here at all\n")
    box = boxed(tmp_path, d)
    got = run("draft", "--box", box, "--narrator", NARRATOR)
    assert got.returncode == 42 and "nothing in this folder" in got.stderr
    got = run("propose", "--box", box, "--narrator", NARRATOR)
    assert got.returncode == 2 and "no question" in got.stderr


def test_a_photo_the_photos_reader_dated_is_asked_about_by_its_day(tmp_path):
    d = tmp_path / "gathered"
    d.mkdir()
    (d / "picnic.jpg.txt").write_text(
        "1958-07-04 14:02:11 album/picnic.jpg\nat 40.9 N, 97.1 W\n"
    )
    text = run("draft", "--box", boxed(tmp_path, d), "--narrator", NARRATOR).stdout
    assert asked(text) == [
        "This photo, album/picnic.jpg, was taken 1958-07-04: who is in it, "
        "and what was happening?"
    ]
    assert "# from: gathered/picnic.jpg.txt:1" in text


def test_the_draft_goes_to_a_file_the_curator_edits(tmp_path):
    box = boxed(tmp_path)
    got = run("draft", "--box", box, "--narrator", NARRATOR, "--to", tmp_path / "q.txt")
    assert got.returncode == 0 and "6 questions for Hazel Acorn" in got.stdout
    assert len(asked((tmp_path / "q.txt").read_text())) == 6
    got = run("draft", "--box", box, "--narrator", NARRATOR,
              "--to", tmp_path / "none" / "q.txt")  # fmt: skip
    assert got.returncode == 2 and "is not a folder" in got.stderr
    assert not (tmp_path / "none").exists()


def test_nothing_is_used_until_the_curator_seals_it(tmp_path):
    box = boxed(tmp_path)
    sheet = tmp_path / "sheet.md"
    subj = proposed(box)
    got = run("sheet", "--box", box, "--narrator", NARRATOR, "--to", sheet)
    assert got.returncode == 2 and "no list for Hazel Acorn is sealed" in got.stderr
    assert not sheet.exists()
    got = run("list", "--box", box)
    assert got.stdout.startswith("waiting   hazel-acorn          6 questions")
    assert f"python kernel.py seal --box {box} {subj}" in got.stdout
    # offered once: the same list again is refused while it waits
    got = run("propose", "--box", box, "--narrator", NARRATOR)
    assert got.returncode == 2 and "already waiting on your seal" in got.stderr

    assert kernel("seal", "--box", box, subj).returncode == 0
    got = run("list", "--box", box)
    assert got.stdout == "sealed    hazel-acorn          6 questions\n"
    written = box / "written" / "interview-prep" / "hazel-acorn" / "questions.txt"
    assert len(asked(written.read_text())) == 6
    got = run("propose", "--box", box, "--narrator", NARRATOR)
    assert got.returncode == 2 and "you approved it at row" in got.stderr


def test_the_curator_s_own_edit_is_what_they_seal(tmp_path):
    box = boxed(tmp_path)
    mine = tmp_path / "mine.txt"
    mine.write_text(
        "every: 0\n\nWhat did the flood take?\n# a note to myself\nWho drove?\n"
    )
    subj = proposed(box, "--from", mine)
    assert kernel("seal", "--box", box, subj).returncode == 0
    sheet = tmp_path / "sheet.md"
    got = run("sheet", "--box", box, "--narrator", NARRATOR, "--to", sheet)
    assert got.returncode == 0, got.stderr
    text = sheet.read_text()
    assert "1. What did the flood take?\n2. Who drove?\n" in text
    assert "a note to myself" not in text
    empty = tmp_path / "empty.txt"
    empty.write_text("# only notes\nevery: 3\n")
    got = run("propose", "--box", box, "--narrator", NARRATOR, "--from", empty)
    assert got.returncode == 2 and "a list with no question in it" in got.stderr
    got = run("propose", "--box", box, "--narrator", NARRATOR,
              "--from", tmp_path / "missing.txt")  # fmt: skip
    assert got.returncode == 2 and "could not be read" in got.stderr


def test_a_declined_list_is_never_used_and_the_newest_sealed_one_is(tmp_path):
    box = boxed(tmp_path)
    first, second, third = (tmp_path / f"{n}.txt" for n in ("one", "two", "three"))
    first.write_text("Where was the farm?\n")
    second.write_text("Who ran the mill?\n")
    third.write_text("What was the school called?\n")
    a = proposed(box, "--from", first)
    assert kernel("seal", "--box", box, a).returncode == 0
    b = proposed(box, "--from", second)
    assert kernel("decline", "--box", box, b).returncode == 0
    sheet = tmp_path / "sheet.md"
    run("sheet", "--box", box, "--narrator", NARRATOR, "--to", sheet)
    assert "1. Where was the farm?" in sheet.read_text()
    assert "mill" not in sheet.read_text()
    assert "declined  hazel-acorn" in run("list", "--box", box).stdout
    c = proposed(box, "--from", third)
    assert kernel("seal", "--box", box, c).returncode == 0
    run("sheet", "--box", box, "--narrator", NARRATOR, "--to", sheet)
    assert "1. What was the school called?" in sheet.read_text()
    assert "farm" not in sheet.read_text()


def test_the_sheet_holds_what_the_interviewer_wants_in_front_of_them(tmp_path):
    box = boxed(tmp_path)
    assert kernel("seal", "--box", box, proposed(box)).returncode == 0
    sheet = tmp_path / "sheet.md"
    got = run("sheet", "--box", box, "--narrator", NARRATOR, "--to", sheet)
    assert got.returncode == 0 and str(sheet) in got.stdout
    text = sheet.read_text()
    assert text.startswith("# Interview prep: Hazel Acorn\n\nFor the interviewer only.")
    assert "never exported" in text and "consent" in text
    assert "6. One paper gives 1931-06-09" in text
    assert (
        "- gathered/media/picnic.jpg (photo)\n- gathered/media/side-a.mp3 (recording)"
        in text
    )
    assert "- Seward: 3 mentions, first gathered/letters/clipping.md:1:" in text
    assert "- Milford: 2 mentions, first gathered/letters/clipping.md:3:" in text
    assert "## People the folder names\n\n- Tobias: 2 mentions," in text
    assert "## Where the papers disagree\n\n- date, " in text
    assert "  - 1931-06-02 at gathered/letters/flood.md:4: Tobias said" in text
    got = run("sheet", "--box", box, "--narrator", NARRATOR,
              "--to", tmp_path / "none" / "s.md")  # fmt: skip
    assert got.returncode == 2 and "is not a folder" in got.stderr


def test_the_record_holds_no_narrator_s_name(tmp_path):
    box = boxed(tmp_path)
    proposed(box)
    chain = (box / "record.jsonl").read_text()
    assert "Acorn" not in chain and "acorn" not in chain


def test_the_most_named_come_first_then_by_name_and_eight_at_most(tmp_path):
    d = tmp_path / "gathered"
    d.mkdir()
    names = ["Wren", "Abel", "Odile", "Mabel", "Ezra", "Ida", "Cyrus", "Ruth",
             "Ulla", "Gus"]  # fmt: skip
    lines = [f"{n} said the harvest came in late that year." for n in names]
    lines.append("Ruth said the barn burned the next spring.")
    (d / "notes.md").write_text("\n".join(lines) + "\n")
    text = run("draft", "--box", boxed(tmp_path, d), "--narrator", NARRATOR).stdout
    told = [q.split("about ")[1].rstrip("?") for q in asked(text)]
    assert told == ["Ruth", "Abel", "Cyrus", "Ezra", "Gus", "Ida", "Mabel", "Odile"]


def test_a_box_that_isn_t_one_is_refused(tmp_path):
    got = run("list", "--box", tmp_path)
    assert got.returncode == 2 and "is not a box" in got.stderr
    box = boxed(tmp_path)
    assert run("list", "--box", box).returncode == 42
    got = run("draft", "--box", box, "--narrator", "  ")
    assert got.returncode == 2 and "--narrator names who" in got.stderr


def test_names_that_may_be_one_person_are_asked_but_never_the_narrator_s(tmp_path):
    d = tmp_path / "gathered"
    d.mkdir()
    (d / "farm.md").write_text(
        "Tobias Fenn came up from the farm.\n"
        "Uncle Tobias said the bridge went out.\n"
        "Nell Acorn came home. Nell Fenn came too.\n"
        "Nell said the well ran dry.\n"
        "Aunt Hazel, born about 1900, wrote.\n"
        "Hazel said so.\n"
    )
    box = boxed(tmp_path, d)
    got = run("draft", "--box", box, "--narrator", NARRATOR)
    assert got.returncode == 0, got.stderr
    asked = [
        ln for ln in got.stdout.splitlines() if ln and not ln.startswith(("#", "every"))
    ]
    assert asked[-2:] == [
        "Are Tobias Fenn, Tobias and Uncle Tobias one person, or more than one?",
        "Where the papers say only Nell, is it Nell Acorn or Nell Fenn?",
    ], asked
    assert "# from: gathered/farm.md:1, gathered/farm.md:2\nAre Tobias" in got.stdout
    assert not any("Hazel" in q for q in asked[-2:]), "the narrator's own names"
    got = run("propose", "--box", box, "--narrator", NARRATOR)
    subj = re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]
    assert kernel("seal", "--box", box, subj).returncode == 0
    sheet = tmp_path / "sheet.md"
    assert (
        run("sheet", "--box", box, "--narrator", NARRATOR, "--to", sheet).returncode
        == 0
    )
    text = sheet.read_text()
    assert (
        "## Names that may be one person\n\n- Tobias Fenn; Tobias; Uncle Tobias:\n"
        in text
    )
    assert "  - Uncle Tobias: Tobias, with Uncle before (gathered/farm.md:2)\n" in text
    assert "- Nell: Nell Acorn or Nell Fenn (gathered/farm.md:3)\n" in text
