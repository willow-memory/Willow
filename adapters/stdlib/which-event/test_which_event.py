"""which-event: each photo or clip put with the event on record it is from,
by its day, its place and its folder's name; never one chosen for it."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("which_event", HERE / "which_event.py")
we = importlib.util.module_from_spec(spec)
spec.loader.exec_module(we)
NOW = ["--now", "2026-12-08T00:00:00Z"]

IDES = """title: Ides of March
date_start: 2019-03-15
date_end: 2019-03-17
city: Richmond
state_province: VA
lat: 37.5407
lng: -77.4360
"""
EASY = "title: Big Easy Weekender\ndate_rally: 2011-03\ncity: New Orleans\n"
CLOWN = "title: Clown Run 2001\ndate_rally: 2001-??\nlat: 37.53\nlng: -77.43\n"


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def box(tmp_path: Path, files: dict) -> Path:
    pile = tmp_path / "pile"
    for name, text in files.items():
        (pile / name).parent.mkdir(parents=True, exist_ok=True)
        (pile / name).write_text(text)
    b = tmp_path / "box"
    got = run(str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
              "--key", str(tmp_path / "k"), *NOW)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return b


def ask(b: Path, *more: str) -> dict:
    got = run(str(HERE / "which_event.py"), "--box", str(b), "--json", *more)
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


def groups(doc: dict) -> dict[str, list[str]]:
    return {g["name"]: [r["where"] + "  " + r["what"] for r in g["rows"]]
            for g in doc["groups"]}  # fmt: skip


def test_a_clip_and_a_photo_go_with_the_event_of_their_day(tmp_path):
    b = box(tmp_path, {
        "rallies/ides.json.txt": IDES,
        "rallies/easy.json.txt": EASY,
        "media/clip.mov.txt": "2019-03-16 10:02:11 clip.mov\nlocal time, UTC-04:00\n"
                              "at 37.560000 N, 77.460000 W\nruns 2 min 14 s\n",
        "media/dsc01.jpg.txt": "2019-03-14 18:40:00 dsc01.jpg\ncamera Canon\n",
        "media/nola.jpg.txt": "2011-03-20 12:00:00 nola.jpg\n",
        "media/beach.jpg.txt": "2019-08-02 12:00:00 beach.jpg\n",
    })  # fmt: skip
    doc = ask(b)
    assert doc["state"] == "populated"
    assert doc["said"] == (
        "4 photos or clips, 3 with an event, 0 too many to tell, 1 with none"
    )
    got = groups(doc)
    assert got["Ides of March (2019-03-15 to 2019-03-17, Richmond, VA)"] == [
        "media/dsc01.jpg.txt:1  2019-03-14 18:40:00, the day before, place not checked",
        "media/clip.mov.txt:1  2019-03-16 10:02:11, the day of it, 3 km away",
    ]
    assert got["Big Easy Weekender (2011-03, New Orleans)"] == [
        "media/nola.jpg.txt:1  2011-03-20 12:00:00, that month, no day on record, "
        "place not checked"
    ]
    assert got["no event on record that day"] == [
        "media/beach.jpg.txt:1  2019-08-02 12:00:00"
    ]


def test_the_report_reads_as_every_report_does(tmp_path):
    b = box(
        tmp_path,
        {"r/ides.json.txt": IDES, "m/a.jpg.txt": "2019-03-16 10:00:00 a.jpg\n"},
    )
    got = run(str(HERE / "which_event.py"), "--box", str(b))
    assert got.stdout.splitlines() == [
        "which-event: populated, 1 photo or clip, 1 with an event, "
        "0 too many to tell, 0 with none",
        "## Ides of March (2019-03-15 to 2019-03-17, Richmond, VA)",
        "  m/a.jpg.txt:1  2019-03-16 10:00:00, the day of it, place not checked",
    ]


@pytest.mark.parametrize(
    "taken, said",
    [
        ("2019-03-15", "the day of it"),
        ("2019-03-17", "the day of it"),
        ("2019-03-14", "the day before"),
        ("2019-03-18", "the day after"),
        ("2019-03-13", None),
        ("2019-03-19", None),
    ],
)
def test_a_day_either_side_is_the_ride_there_and_back(taken, said):
    ev = we.events({"ides.json.txt": list(enumerate(IDES.splitlines(), 1))})[0]
    mo = {
        "when": datetime.fromisoformat(f"{taken} 12:00:00"),
        "at": None,
        "named": set(),
    }
    got = we.fit(mo, ev, 1)
    assert (got and got[1].split(",")[0]) == (said or None)


def test_more_days_either_side_are_said_when_asked_for(tmp_path):
    b = box(
        tmp_path,
        {"r/ides.json.txt": IDES, "m/a.jpg.txt": "2019-03-12 09:00:00 a.jpg\n"},
    )
    assert groups(ask(b))["no event on record that day"]
    rows = groups(ask(b, "--days", "3"))
    assert rows["Ides of March (2019-03-15 to 2019-03-17, Richmond, VA)"] == [
        "m/a.jpg.txt:1  2019-03-12 09:00:00, 3 days before, place not checked"
    ]


def test_an_event_far_from_where_it_was_taken_is_not_the_one(tmp_path):
    b = box(tmp_path, {
        "r/ides.json.txt": IDES,
        "m/a.jpg.txt": "2019-03-16 10:00:00 a.jpg\nat 48.858400 N, 2.294500 E\n",
    })  # fmt: skip
    assert list(groups(ask(b))) == ["no event on record that day"]


def test_a_folder_named_for_the_event_tells_which_of_a_months_it_is(tmp_path):
    files = {f"r/{i}.json.txt": f"title: {t}\ndate_rally: 2008-08\n"
             for i, t in enumerate(["Isle of Wight", "Camp Scoot", "Meltdown"])}  # fmt: skip
    files["m/IOW 2008/a.jpg.txt"] = "2008-08-09 11:00:00 IOW 2008/a.jpg\n"
    files["m/Meltdown/b.jpg.txt"] = "2008-08-10 11:00:00 Meltdown/b.jpg\n"
    got = groups(ask(box(tmp_path, files)))
    assert got["Isle of Wight (2008-08)"] == [
        "m/IOW 2008/a.jpg.txt:1  2008-08-09 11:00:00, that month, no day on record, "
        "its folder names it, place not checked"
    ]
    assert [r.split("  ")[0] for r in got["Meltdown (2008-08)"]] == [
        "m/Meltdown/b.jpg.txt:1"
    ]
    assert "Camp Scoot (2008-08)" not in got


def test_as_sure_of_two_it_is_listed_with_each_never_one_chosen(tmp_path):
    b = box(tmp_path, {
        "r/a.json.txt": "title: Camp Scoot\ndate_rally: 2008-08\n",
        "r/b.json.txt": "title: Meltdown\ndate_rally: 2008-08\n",
        "m/x.jpg.txt": "2008-08-09 11:00:00 x.jpg\n",
    })  # fmt: skip
    got = groups(ask(b))
    assert [rows[0].endswith(", one of 2") for rows in got.values()] == [True, True]


def test_more_than_five_as_sure_are_too_many_to_tell(tmp_path):
    files = {f"r/{i}.json.txt": f"title: Rally {w}\ndate_rally: 2008-08\n"
             for i, w in enumerate("alpha bravo charlie delta echo foxtrot".split())}  # fmt: skip
    files["m/x.jpg.txt"] = "2008-08-09 11:00:00 x.jpg\n"
    doc = ask(box(tmp_path, files))
    assert groups(doc) == {
        "too many events to tell": [
            "m/x.jpg.txt:1  2008-08-09 11:00:00, one of 6 events as likely; "
            "a folder named for it would tell"
        ]
    }
    assert doc["said"].endswith("0 with an event, 1 too many to tell, 0 with none")


@pytest.mark.parametrize(
    "record",
    [
        CLOWN,  # a ? in its date
        "title: Somewhere\ndate_rally: 2008\n",  # a year alone
        "date_rally: 2008-08\ncity: Leeds\n",  # no title
        "title: Leeds\nnotes: 2008-08-09\n",  # a date not named as one
        "title: Leeds\ndate: 2008-13\n",  # no such month
    ],
)
def test_a_record_too_loose_to_put_a_photo_with_is_passed_over(record):
    assert we.events({"r.json.txt": list(enumerate(record.splitlines(), 1))}) == []


def test_a_box_with_no_photo_or_clip_is_empty(tmp_path):
    doc = ask(
        box(tmp_path, {"r/ides.json.txt": IDES, "notes.md": "2019-03-16 a day\n"})
    )
    assert doc == {"addon": "which-event", "state": "empty",
                   "said": "no photo or clip in the box; 1 event on record",
                   "groups": []}  # fmt: skip


def test_where_it_was_taken_reads_both_hemispheres():
    assert we.place("at 33.868800 S, 151.209300 E") == (-33.8688, 151.2093)
    assert we.place("at 37.560000 N, 77.460000 W") == (37.56, -77.46)
    assert we.place("in Paris") is None
    assert round(we.km((37.5407, -77.4360), (37.56, -77.46))) == 3


def test_a_bad_command_line_or_a_folder_that_is_no_box_is_refused(tmp_path):
    for argv in ([], ["--box"], ["--box", str(tmp_path), "--days", "x"],
                 ["--box", str(tmp_path), "extra"]):  # fmt: skip
        got = run(str(HERE / "which_event.py"), *argv)
        assert got.returncode == 2 and "which_event.py" in got.stderr
    got = run(str(HERE / "which_event.py"), "--box", str(tmp_path))
    assert got.returncode == 2 and "not a kernel box" in got.stderr


def test_a_log_line_dated_to_the_minute_is_no_photo(tmp_path):
    b = box(tmp_path, {"r/ides.json.txt": IDES,
                       "log.md": "2019-03-16 06:10 query: tasking channel status\n"})  # fmt: skip
    assert ask(b)["state"] == "empty"


@pytest.mark.parametrize(
    "taken, fits",
    [("2008-08-01", True), ("2008-08-31", True), ("2008-07-31", False),
     ("2008-09-01", False)],
)  # fmt: skip
def test_a_month_on_record_is_its_first_day_to_its_last(taken, fits):
    ev = we.events({"r.json.txt": [(1, "title: Meltdown"), (2, "date_rally: 2008-08")]})
    mo = {
        "when": datetime.fromisoformat(f"{taken} 00:00:00"),
        "at": None,
        "named": set(),
    }
    assert (we.fit(mo, ev[0], 0) is not None) == fits
