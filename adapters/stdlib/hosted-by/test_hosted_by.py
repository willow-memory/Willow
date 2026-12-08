"""hosted-by: which club put on an event on record, in a member's own word,
kept as a file of theirs; each group's events listed, and two members'
different word both kept, never one chosen."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
SCRIPT = HERE / "hosted_by.py"
spec = importlib.util.spec_from_file_location("hosted_by", SCRIPT)
hb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hb)
NOW = ["--now", "2026-12-08T00:00:00Z"]

RALLIES = {
    "rallies/2003-09-campscoot.json.txt": "title: Camp Scoot - 2003\nyear: 2003\n"
    "date_rally: 2003-09\nphoto_count: 298\n",
    "rallies/2007-08-campscoot.json.txt": "title: Camp Scoot\nyear: 2007\n"
    "date_rally: 2007-08\n",
    "rallies/2008-06-pharaohs15.json.txt": "title: Pharaohs 15 Year Rally\n"
    "date_rally: 2008-06\n",
    "rallies/pharaohs-15-year.json.txt": "title: Pharaohs 15 Year\nyear: 2008\n",
    "rallies/notes.md": "Camp Scoot was up in the mountains.\n",
}


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


@pytest.fixture
def box(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    for name, text in RALLIES.items():
        (pile / name).parent.mkdir(parents=True, exist_ok=True)
        (pile / name).write_text(text)
    (pile / "sweetpea").mkdir()
    (pile / "riggs").mkdir()
    b = tmp_path / "box"
    got = run(str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
              "--key", str(tmp_path / "k"), *NOW)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return b


def link(b: Path, who: str, event: str, group: str, *more: str):
    folder = b.parent / "pile" / who.lower()
    return run(str(SCRIPT), "link", "--box", str(b), "--to", str(folder),
               "--event", event, "--group", group, "--by", who, *more, *NOW)  # fmt: skip


def listed(b: Path, *more: str) -> dict:
    got = run(str(SCRIPT), "list", "--box", str(b), "--json", *more)
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


def test_a_members_word_is_a_file_of_theirs_that_says_it_in_a_sentence(box):
    got = link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs", "--kind", "rally")
    assert got.returncode == 0, got.stderr
    file = box.parent / "pile/sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt"
    assert file.read_text().splitlines() == [
        "Camp Scoot 2007 was a Pharaohs rally, said by SweetPea on 2026-12-08.",
        "group: Pharaohs",
        "event: Camp Scoot",
        "when: 2007-08",
        "on record: rallies/2007-08-campscoot.json.txt:1",
        "said_by: SweetPea",
        "said_on: 2026-12-08",
    ]
    assert got.stdout.splitlines()[1] == (
        "  Camp Scoot 2007 was a Pharaohs rally, said by SweetPea on 2026-12-08."
    )
    ask = run(str(KERNEL), "bite", "--box", str(box), "which club ran Camp Scoot 2007")
    assert "sweetpea/2007-08 Camp Scoot" in ask.stdout


def test_each_groups_events_are_listed_in_order(box):
    assert link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs").returncode == 0
    assert link(box, "SweetPea", "Camp Scoot 2003", "Atomic SC").returncode == 0
    doc = listed(box)
    assert doc["said"] == "2 links, 2 groups, 0 events said two ways"
    assert [(g["name"], [r["what"] for r in g["rows"]]) for g in doc["groups"]] == [
        ("Atomic SC", ["2003-09  Camp Scoot, said by SweetPea on 2026-12-08"]),
        ("Pharaohs", ["2007-08  Camp Scoot, said by SweetPea on 2026-12-08"]),
    ]
    one = listed(box, "--group", "atomic sc")
    assert [g["name"] for g in one["groups"]] == ["Atomic SC"]
    assert link(box, "SweetPea", "Camp Scoot 2003", "Atomic SC").stdout == ""


def test_the_list_reads_as_every_report_does(box):
    link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs")
    got = run(str(SCRIPT), "list", "--box", str(box))
    assert got.stdout.splitlines() == [
        "hosted-by: populated, 1 link, 1 group, 0 events said two ways",
        "## Pharaohs",
        "  sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:1  "
        "2007-08  Camp Scoot, said by SweetPea on 2026-12-08",
    ]


def test_two_members_different_word_is_listed_both_ways_neither_chosen(box):
    link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs")
    link(box, "Riggs", "Camp Scoot 2007", "Atomic SC")
    doc = listed(box)
    assert doc["said"] == "2 links, 2 groups, 1 event said two ways"
    two = {g["name"]: [r["what"] for r in g["rows"]] for g in doc["groups"]}
    assert two["said two ways"] == [
        "2007-08  Camp Scoot: Atomic SC, said by Riggs",
        "2007-08  Camp Scoot: Pharaohs, said by SweetPea",
    ]


def test_a_members_word_is_never_written_over(box):
    assert link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs").returncode == 0
    again = link(box, "SweetPea", "camp scoot 2007", "pharaohs")
    assert again.returncode == 2 and "said so already" in again.stderr
    other = link(box, "SweetPea", "Camp Scoot 2007", "Atomic SC")
    assert other.returncode == 2
    assert "was Pharaohs's" in other.stderr and "delete that file first" in other.stderr
    assert len(list((box.parent / "pile/sweetpea").iterdir())) == 1


def test_words_that_fit_several_events_name_none_until_at_says(box):
    got = link(box, "SweetPea", "Camp Scoot", "Pharaohs")
    assert got.returncode == 2
    assert got.stderr.splitlines() == [
        "refused: 2 events on record fit Camp Scoot; name the one with --at WHERE:",
        "  rallies/2003-09-campscoot.json.txt:1  Camp Scoot - 2003 (2003-09)",
        "  rallies/2007-08-campscoot.json.txt:1  Camp Scoot (2007-08)",
    ]
    at = link(box, "SweetPea", "Camp Scoot", "Pharaohs",
              "--at", "rallies/2003-09-campscoot.json.txt:1")  # fmt: skip
    assert at.returncode == 0 and "Camp Scoot 2003 was a Pharaohs" in at.stdout


def test_the_title_that_is_the_words_exactly_is_the_one(box):
    got = link(box, "SweetPea", "Pharaohs 15 Year", "Pharaohs")
    assert got.returncode == 0, got.stderr
    assert (
        "on record: rallies/pharaohs-15-year.json.txt:1"
        in (
            box.parent
            / "pile/sweetpea/2008 Pharaohs 15 Year -- Pharaohs (SweetPea).txt"
        ).read_text()
    )


def test_one_event_told_twice_is_linked_by_both_records(box):
    got = link(box, "SweetPea", "Pharaohs 15 Year", "Pharaohs",
               "--at", "rallies/pharaohs-15-year.json.txt:1",
               "--at", "rallies/2008-06-pharaohs15.json.txt:1")  # fmt: skip
    assert got.returncode == 0, got.stderr
    text = next((box.parent / "pile/sweetpea").iterdir()).read_text()
    assert "when: 2008-06" in text
    assert text.count("on record: ") == 2


@pytest.mark.parametrize(
    "event, at, why",
    [
        ("Moab 2003", [], "no event on record is Moab 2003"),
        ("Camp Scoot", ["rallies/nowhere.txt:1"], "no event on record at"),
        ("up in the mountains", [], "no event on record is"),
    ],
)
def test_an_event_not_on_record_is_refused(box, event, at, why):
    more = [x for a in at for x in ("--at", a)]
    got = link(box, "SweetPea", event, "Pharaohs", *more)
    assert got.returncode == 2 and why in got.stderr
    assert not any((box.parent / "pile/sweetpea").iterdir())


def test_a_missing_folder_or_a_word_on_two_lines_is_refused(box):
    got = run(str(SCRIPT), "link", "--box", str(box), "--to", str(box.parent / "no"),
              "--event", "Camp Scoot 2007", "--group", "P", "--by", "S")  # fmt: skip
    assert got.returncode == 2 and "make it first" in got.stderr
    assert not (box.parent / "no").exists()
    for bad in ("Phar\naohs", "  ", "a\x1b[2Jb"):
        got = link(box, "SweetPea", "Camp Scoot 2007", bad)
        assert got.returncode == 2 and "--group needs words on one line" in got.stderr


def test_a_link_kept_in_the_archive_by_its_keys_is_listed_too(box):
    (box.parent / "pile/club.md").write_text(
        "club: Pharaohs\nrally: Pharaohs 30th Anniversary\nwhen: 2023\n"
        "said_by: Fat Bastard\n\ntitle: no link here\nsaid_by: nobody\n"
    )
    doc = listed(box)
    assert [r["what"] for g in doc["groups"] for r in g["rows"]] == [
        "2023  Pharaohs 30th Anniversary, said by Fat Bastard"
    ]


def test_a_box_with_no_link_is_empty(box):
    assert listed(box) == {
        "addon": "hosted-by",
        "state": "empty",
        "said": "no link in the box; hosted_by.py link says one",
        "groups": [],
    }
    assert listed(box, "--group", "Pharaohs")["said"].startswith("no link to Pharaohs")


@pytest.mark.parametrize(
    "fields, when",
    [
        ({"date_rally": "2007-08"}, "2007-08"),
        ({"year": "2008"}, "2008"),
        ({"date_start": "2019-03-15", "year": "2019"}, "2019-03-15"),
        ({"date": "2008-13"}, ""),
        ({"year": "08"}, ""),
        ({"notes": "2008-08"}, ""),
    ],
)
def test_when_an_event_was_is_read_from_a_line_named_for_it(fields, when):
    assert hb.when_of(fields) == when


def test_a_bad_command_line_or_a_folder_that_is_no_box_is_refused(tmp_path):
    for argv in ([], ["link"], ["list"], ["what", "--box", "x"],
                 ["list", "--box", str(tmp_path), "--box", "y"],
                 ["list", "--box", str(tmp_path), "--to"],
                 ["link", "--box", str(tmp_path), "--to", str(tmp_path)],
                 ["link", "--json", "--box", "b", "--to", "t", "--event", "e",
                  "--group", "g", "--by", "w"]):  # fmt: skip
        got = run(str(SCRIPT), *argv)
        assert got.returncode == 2 and "hosted_by.py" in got.stderr, argv
    got = run(str(SCRIPT), "list", "--box", str(tmp_path))
    assert got.returncode == 2 and "not a kernel box" in got.stderr


def test_a_long_where_is_cut_to_sixty_columns_and_the_rest_line_up_to_it():
    doc = hb.report("hosted-by", "populated", "2 links", [
        ("Pharaohs", [("x" * 61, "a"), ("y", "b")])])  # fmt: skip
    assert hb.report_text(doc).splitlines()[2:] == [
        "  " + "x" * 61 + "  a",
        "  y" + " " * 59 + "  b",
    ]
