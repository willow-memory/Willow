"""hosted-by: which club put on an event on record, in a member's own word,
kept as a file of theirs; each group's events listed, and two members'
different word both kept, never one chosen."""

from __future__ import annotations

import importlib.util
import json
import shutil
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
    for who in ("sweetpea", "riggs"):
        (tmp_path / "members" / who).mkdir(parents=True)
    b = tmp_path / "box"
    got = run(str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
              "--key", str(tmp_path / "k"), *NOW)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return b


def bring(b: Path) -> None:
    """The members' folders read by the box, as a runtime's bring mirrors
    them in: kept apart from it, never written in it."""
    for name in ("members", "seeds"):
        if (b.parent / name).is_dir():
            shutil.copytree(
                b.parent / name, b.parent / "pile" / name, dirs_exist_ok=True
            )


def link(b: Path, who: str, event: str, group: str, *more: str):
    folder = b.parent / "members" / who.lower()
    got = run(str(SCRIPT), "link", "--box", str(b), "--to", str(folder),
              "--event", event, "--group", group, "--by", who, *more, *NOW)  # fmt: skip
    bring(b)
    return got


def listed(b: Path, *more: str) -> dict:
    got = run(str(SCRIPT), "list", "--box", str(b), "--json", *more)
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


def test_a_members_word_is_a_file_of_theirs_that_says_it_in_a_sentence(box):
    got = link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs", "--kind", "rally")
    assert got.returncode == 0, got.stderr
    file = box.parent / "members/sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt"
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
    assert "members/sweetpea/2007-08 Camp Scoot" in ask.stdout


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
        "  members/sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:1  "
        "2007-08  Camp Scoot, said by SweetPea on 2026-12-08",
    ]


def test_two_members_different_word_is_listed_both_ways_neither_chosen(box):
    link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs")
    link(box, "Riggs", "Camp Scoot 2007", "Atomic SC")
    doc = listed(box)
    assert doc["said"] == "2 links, 2 groups, 1 event said two ways"
    two = {g["name"]: [r["what"] for r in g["rows"]] for g in doc["groups"]}
    assert two["said two ways"] == [
        "2007-08  Camp Scoot: Atomic SC, said by Riggs on 2026-12-08",
        "2007-08  Camp Scoot: Pharaohs, said by SweetPea on 2026-12-08",
    ]


def test_a_members_word_is_never_written_over(box):
    assert link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs").returncode == 0
    again = link(box, "SweetPea", "camp scoot 2007", "pharaohs")
    assert again.returncode == 2 and "said so already" in again.stderr
    other = link(box, "SweetPea", "Camp Scoot 2007", "Atomic SC")
    assert other.returncode == 2
    assert "was Pharaohs's" in other.stderr and "delete that file first" in other.stderr
    assert len(list((box.parent / "members/sweetpea").iterdir())) == 1


def test_words_that_fit_several_events_name_none_until_at_says(box):
    got = link(box, "SweetPea", "Camp Scoot", "Pharaohs")
    assert got.returncode == 2
    assert got.stderr.splitlines() == [
        "refused: 2 events on record fit Camp Scoot; name the one with --at WHERE, "
        "or all its years with --series:",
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
            / "members/sweetpea/2008 Pharaohs 15 Year -- Pharaohs (SweetPea).txt"
        ).read_text()
    )


def test_one_event_told_twice_is_linked_by_both_records(box):
    got = link(box, "SweetPea", "Pharaohs 15 Year", "Pharaohs",
               "--at", "rallies/pharaohs-15-year.json.txt:1",
               "--at", "rallies/2008-06-pharaohs15.json.txt:1")  # fmt: skip
    assert got.returncode == 0, got.stderr
    text = next((box.parent / "members/sweetpea").iterdir()).read_text()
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
    assert not any((box.parent / "members/sweetpea").iterdir())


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


def test_a_whole_series_or_its_years_is_linked_in_one_go(box):
    for y in ("2004", "2005"):
        (box.parent / f"pile/rallies/{y}-08-campscoot.json.txt").write_text(
            f"title: Camp Scoot {'X' if y == '2005' else ''}\ndate_rally: {y}-08\n"
        )
    got = link(
        box, "SweetPea", "Camp Scoot", "Atomic SC", "--series", "--years", "2003-2004"
    )
    assert got.returncode == 0, got.stderr
    assert got.stdout.splitlines()[-1] == "2 of 2 in the series written"
    rest = link(box, "SweetPea", "Camp Scoot", "Pharaohs", "--series")
    assert rest.stdout.splitlines()[-3:] == [
        "  2003-09  left: SweetPea said Camp Scoot 2003-09 was Atomic SC's, at "
        "members/sweetpea/2003-09 Camp Scoot -- Atomic SC (SweetPea).txt:1; "
        "delete that file first to say otherwise",
        "  2004-08  left: SweetPea said Camp Scoot 2004-08 was Atomic SC's, at "
        "members/sweetpea/2004-08 Camp Scoot -- Atomic SC (SweetPea).txt:1; "
        "delete that file first to say otherwise",
        "2 of 4 in the series written",
    ]
    again = link(
        box, "SweetPea", "Camp Scoot", "Pharaohs", "--series", "--years", "2007"
    )
    assert again.returncode == 2 and "said so already" in again.stdout
    for bad in (["--years", "2007-08"], ["--years", "x"]):
        got = link(box, "SweetPea", "Camp Scoot", "Pharaohs", *bad)
        assert got.returncode == 2 and "--years is a year" in got.stderr
    none = link(
        box, "SweetPea", "Camp Scoot", "Pharaohs", "--series", "--years", "1999"
    )
    assert none.returncode == 2 and "no event on record is in the series" in none.stderr
    both = link(box, "SweetPea", "Camp Scoot", "P", "--series", "--at", "x:1")
    assert both.returncode == 2 and "--at names records" in both.stderr


@pytest.mark.parametrize(
    "title, core",
    [
        ("Slaughterhouse X - 2004", "slaughterhouse"),
        ("Slaughterhouse 2002", "slaughterhouse"),
        ("Pharaohs 15 Year Rally", "pharaohs"),
        ("Pharaohs 25th Anniversary", "pharaohs"),
        ("Monkey Run XI", "monkey run"),
        ("Annual Civic Ride", "civic ride"),
        ("Mix Run", "mix run"),
    ],
)
def test_a_series_is_its_title_without_what_changes_year_to_year(title, core):
    assert hb.series_of(title, "rally") == core


def test_a_rally_whose_name_holds_a_club_is_seeded_by_its_name(box):
    (box.parent / "pile/rallies/stranglers.json.txt").write_text(
        "title: Boston Stranglers - Tits & Ashby\ndate_rally: 2005-06\n"
    )
    groups = box.parent / "clubs.txt"
    groups.write_text("# NASA's\nBoston Stranglers = BS\n\nPharaohs  # the club\nSC\n")
    link(box, "SweetPea", "Pharaohs 15 Year", "Pharaohs")
    seeds = box.parent / "seeds"
    seeds.mkdir()
    inside = run(str(SCRIPT), "seed", "--box", str(box), "--to", str(box.parent / "pile"),
                 "--groups", str(groups))  # fmt: skip
    assert inside.returncode == 2 and "is what the box reads" in inside.stderr
    got = run(str(SCRIPT), "seed", "--box", str(box), "--to", str(seeds),
              "--groups", str(groups), "--kind", "rally", *NOW)  # fmt: skip
    assert got.stdout == (
        f"seeded 2 links from events' names into {seeds}; 1 there already\n"
    )
    files = sorted(p.name for p in seeds.iterdir())
    assert files == [
        "2005-06 Boston Stranglers - Tits & Ashby -- Boston Stranglers (its name).txt",
        "2008-06 Pharaohs 15 Year Rally -- Pharaohs (its name).txt",
    ]
    assert (seeds / files[0]).read_text().splitlines()[0] == (
        "Boston Stranglers - Tits & Ashby 2005 was a Boston Stranglers rally, by its name."
    )
    bring(box)
    rows = [r["what"] for g in listed(box)["groups"] for r in g["rows"]]
    assert "2005-06  Boston Stranglers - Tits & Ashby, from its name" in rows
    again = run(str(SCRIPT), "seed", "--box", str(box), "--to", str(seeds),
                "--groups", str(groups), *NOW)  # fmt: skip
    assert (
        again.stdout.startswith("seeded 0 links") and "3 there already" in again.stdout
    )
    for bad in ("# none\n", None):
        g = box.parent / "bad.txt"
        if bad is None:
            g.write_bytes(b"\xff\xfe")
        else:
            g.write_text(bad)
        got = run(str(SCRIPT), "seed", "--box", str(box), "--to", str(seeds),
                  "--groups", str(g))  # fmt: skip
        assert got.returncode == 2


def test_each_series_says_which_of_its_events_have_a_group(box):
    link(box, "SweetPea", "Camp Scoot 2007", "Pharaohs")
    got = run(str(SCRIPT), "series", "--box", str(box), "--kind", "rally")
    assert got.stdout.splitlines() == [
        "hosted-by: populated, 2 series, 4 events, 1 with a group",
        "## camp scoot: 2 events, 2003 to 2007, 1 with a group",
        "  rallies/2003-09-campscoot.json.txt:1   2003-09  Camp Scoot - 2003: no group yet",
        "  rallies/2007-08-campscoot.json.txt:1   2007-08  Camp Scoot: Pharaohs "
        "(said by SweetPea on 2026-12-08)",
        "## pharaohs: 2 events, 2008 to 2008, 0 with a group",
        "  rallies/pharaohs-15-year.json.txt:1    2008  Pharaohs 15 Year: no group yet",
        "  rallies/2008-06-pharaohs15.json.txt:1  2008-06  Pharaohs 15 Year Rally: no group yet",
    ]
    waiting = run(str(SCRIPT), "series", "--box", str(box), "--kind", "rally",
                  "--waiting", "--json")  # fmt: skip
    doc = json.loads(waiting.stdout)
    assert doc["said"] == "2 series, 4 events, 1 with a group; 1 with none"
    assert [g["name"] for g in doc["groups"]] == [
        "pharaohs: 2 events, 2008 to 2008, 0 with a group"
    ]


def test_a_box_with_no_event_twice_has_no_series(tmp_path):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "a.txt").write_text("title: Moab\nyear: 2003\n")
    b = tmp_path / "box"
    run(
        str(KERNEL),
        "init",
        "--box",
        str(b),
        "--pile",
        str(pile),
        "--key",
        str(tmp_path / "k"),
    )
    got = run(str(SCRIPT), "series", "--box", str(b), "--json")
    assert json.loads(got.stdout)["said"] == "no event on record more than once"


def test_the_sentence_reads_an_before_a_vowel_and_says_a_year_once(
    tmp_path, monkeypatch
):
    folder = tmp_path / "f"
    folder.mkdir()
    monkeypatch.setattr(sys, "argv", ["hosted_by.py", "link", "--to", str(folder)])
    ev = [{"title": "Clown Run 2001", "when": "2001", "where": "r.txt:1"}]
    said = hb.write_link(folder, ev, "Atomic SC", "rally", "2026-12-08", by="SweetPea")
    assert said.splitlines()[1] == (
        "  Clown Run 2001 was an Atomic SC rally, said by SweetPea on 2026-12-08."
    )
    assert (
        hb.write_link(folder, ev, "Atomic SC", "rally", "2026-12-08", by="SweetPea")
        == ""
    )


def test_a_folder_the_box_reads_is_never_written_to(box):
    for where in ("pile", "pile/rallies"):
        got = run(str(SCRIPT), "link", "--box", str(box), "--to", str(box.parent / where),
                  "--event", "Camp Scoot 2007", "--group", "P", "--by", "S")  # fmt: skip
        assert got.returncode == 2 and "is what the box reads" in got.stderr
    assert sorted(p.name for p in (box.parent / "pile").iterdir()) == ["rallies"]


def test_a_members_word_not_yet_read_by_the_box_is_never_written_over(box):
    folder = box.parent / "members/sweetpea"
    first = ["link", "--box", str(box), "--to", str(folder), "--event", "Camp Scoot 2007",
             "--by", "SweetPea", *NOW]  # fmt: skip
    assert run(str(SCRIPT), *first, "--group", "Pharaohs").returncode == 0
    got = run(str(SCRIPT), *first, "--group", "Atomic SC")
    assert got.returncode == 2
    assert "at sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:1" in got.stderr
