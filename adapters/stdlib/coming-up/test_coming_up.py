"""coming-up: dated lines in the window, soonest first, read as the kernel
reads dates, with a calendar's bare start line given its summary."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("coming_up", HERE / "coming_up.py")
cu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cu)
NOW = ["--now", "2026-10-23T00:00:00Z"]


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def box(tmp_path: Path, files: dict) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    for name, text in files.items():
        (pile / name).write_text(text)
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
        *NOW,
    )
    return b


def test_the_window_soonest_first_and_dates_as_the_kernel_reads_them(tmp_path):
    b = box(tmp_path, {"notes.md": (
        "Dentist 2026-10-30.\n\nInsurance ends 31/10/2026 unless renewed.\n\n"
        "Last year: 2025-10-30.\n\nFar off: 2027-01-01.\n\nAmbiguous: 11/03/2026.\n"
    )})  # fmt: skip
    got = run(str(HERE / "coming_up.py"), "--box", str(b), *NOW)
    assert got.returncode == 0
    assert got.stdout.splitlines() == [
        "coming-up: populated, 2 dated lines between 2026-10-23 and 2026-11-06, the next on 2026-10-30",
        "## 2026-10-30",
        "  notes.md:1  Dentist 2026-10-30.",
        "## 2026-10-31",
        "  notes.md:3  Insurance ends 31/10/2026 unless renewed.",
    ]
    doc = json.loads(
        run(str(HERE / "coming_up.py"), "--box", str(b), "--json", *NOW).stdout
    )
    assert doc["state"] == "populated" and doc["addon"] == "coming-up"
    assert doc["groups"] == [
        {"name": "2026-10-30", "rows": [{"where": "notes.md:1", "what": "Dentist 2026-10-30."}]},
        {"name": "2026-10-31", "rows": [{"where": "notes.md:3", "what": "Insurance ends 31/10/2026 unless renewed."}]},
    ]  # fmt: skip
    wide = run(str(HERE / "coming_up.py"), "--box", str(b), "--days", "90", *NOW).stdout
    assert "2027-01-01" in wide and "11/03/2026" not in wide  # never guessed


def test_a_refusal_is_exit_2_on_stderr_and_no_report(tmp_path):
    got = run(str(HERE / "coming_up.py"), "--box", str(tmp_path / "none"), *NOW)
    assert got.returncode == 2 and got.stdout == "" and "refused" in got.stderr


def test_a_calendars_start_line_is_given_its_summary_across_a_passage_cut(tmp_path):
    filler = "".join(f"DESCRIPTION:line {i} of a long note\n" for i in range(18))
    ics = (f"BEGIN:VEVENT\n{filler}DTSTART;VALUE=DATE:20261028\nSUMMARY:Tune - Ybarra\n"
           "END:VEVENT\n")  # fmt: skip
    b = box(tmp_path, {"calendar.ics": ics})
    out = run(str(HERE / "coming_up.py"), "--box", str(b), *NOW).stdout
    assert "DTSTART;VALUE=DATE:20261028  SUMMARY:Tune - Ybarra" in out


def test_nothing_in_the_window_and_an_impossible_date(tmp_path):
    b = box(tmp_path, {"a.md": "Next year 2027-05-01. Not a day: 2026-02-31.\n"})
    got = run(str(HERE / "coming_up.py"), "--box", str(b), *NOW)
    assert got.returncode == 0  # nothing found is not a thing waiting on you
    assert got.stdout.splitlines() == [
        "coming-up: empty, nothing dated between 2026-10-23 and 2026-11-06"
    ]
    doc = json.loads(
        run(str(HERE / "coming_up.py"), "--box", str(b), "--json", *NOW).stdout
    )
    assert doc == {"addon": "coming-up", "state": "empty", "groups": [],
                   "said": "nothing dated between 2026-10-23 and 2026-11-06"}  # fmt: skip
    pile = [
        {"path": "a.md", "line": 1, "text": "2026-10-31 then 2026-02-31", "id": "x"}
    ]
    assert cu.coming(pile, date(2026, 10, 23), 14)[0][0] == date(2026, 10, 31)


def test_a_bare_start_line_skips_a_dated_line_to_reach_its_summary(tmp_path):
    """The next line with its own date is another event, never this one's
    summary: the summary is the first undated line that says something."""
    b = box(tmp_path, {"cal.ics": "DTSTART:20261028\nRENEWAL 2026-11-30 at the bank\n"
                                  "SUMMARY:Dentist at ten\n"})  # fmt: skip
    got = run(str(HERE / "coming_up.py"), "--box", str(b), *NOW)
    assert "DTSTART:20261028  SUMMARY:Dentist at ten" in got.stdout
    assert "DTSTART:20261028  RENEWAL" not in got.stdout


def pile_of(**files: str) -> list[dict]:
    return [{"path": name, "line": 1, "text": text} for name, text in files.items()]


def soon(pile: list[dict], today: str = "2026-10-24", days: int = 30) -> list:
    return [
        (str(d), place)
        for d, place, _ in cu.coming(pile, date.fromisoformat(today), days)
    ]


def test_a_yearly_event_and_a_birthday_come_up_on_this_years_date():
    pile = pile_of(**{
        "cal.txt": "2022-11-03  Car rego due  (yearly, from this date)\n"
                   "notes: renew before 3 Nov\nrepeats: FREQ=YEARLY",
        "people.txt": "contact: Mags Doyle\nbirthday: 1957-10-30",
    })  # fmt: skip
    assert soon(pile) == [("2026-10-30", "people.txt:2"), ("2026-11-03", "cal.txt:1")]
    hits = cu.coming(pile, date(2026, 10, 24), 30)
    assert hits[0][2] == "birthday: 1957-10-30  (every year)"
    assert hits[1][2].startswith("2022-11-03  Car rego due")


def test_a_raw_calendar_rule_belongs_to_its_dtstart_and_shows_its_summary():
    raw = ("BEGIN:VEVENT\nDTSTAMP:20261024T000000Z\nDTSTART;VALUE=DATE:20221103\n"
           "DTEND;VALUE=DATE:20221104\nRRULE:FREQ=YEARLY\nSUMMARY:Car rego due\n"
           "END:VEVENT")  # fmt: skip
    hits = cu.coming(pile_of(**{"home.ics": raw}), date(2026, 10, 25), 30)
    assert [(str(d), p, t) for d, p, t in hits] == [
        (
            "2026-11-03",
            "home.ics:3",
            "DTSTART;VALUE=DATE:20221103  SUMMARY:Car rego due",
        )
    ]


def test_each_rule_is_kept_to():
    def on(rule: str, start: str, today: str, days: int = 60) -> list[str]:
        got = cu.repeats(date.fromisoformat(start), rule, date.fromisoformat(today),
                         date.fromisoformat(today) + cu.timedelta(days=days))  # fmt: skip
        return [str(d) for d in got]

    assert on("FREQ=MONTHLY", "2026-01-31", "2026-02-01") == ["2026-03-31"]  # no 31 Feb
    assert on("FREQ=YEARLY", "2024-02-29", "2027-01-01", 800) == ["2028-02-29"]
    assert on("FREQ=WEEKLY;INTERVAL=2", "2026-10-01", "2026-10-02", 30) == [
        "2026-10-15", "2026-10-29"]  # fmt: skip
    assert on("FREQ=DAILY;COUNT=3", "2026-10-01", "2026-10-02") == [
        "2026-10-02",
        "2026-10-03",
    ]
    assert on("FREQ=WEEKLY;UNTIL=20261015T000000Z", "2026-10-01", "2026-10-02") == [
        "2026-10-08", "2026-10-15"]  # fmt: skip
    assert (
        on("FREQ=WEEKLY;BYDAY=MO,TH", "2026-10-01", "2026-10-02") == []
    )  # not guessed
    assert on("FREQ=HOURLY", "2026-10-01", "2026-10-02") == []


def test_a_rule_stops_looking_up_at_its_paragraph_or_event():
    pile = pile_of(**{"cal.txt": "2020-11-03  Old thing\n\nrepeats: FREQ=YEARLY"})
    assert soon(pile) == [], "a rule with no start in its own paragraph counts nothing"


def test_a_date_written_out_in_a_sentence_comes_up():
    pile = [{"path": "henley/attendance.md", "line": 3,
             "text": "Witness statements due by 31 July 2026.\nRenews in July, no day.\n"
                     "Hearing on July 2, 2026 at ten."}]  # fmt: skip
    got = cu.coming(pile, date(2026, 7, 1), 30)
    assert [(str(d), w) for d, w, _ in got] == [
        ("2026-07-02", "henley/attendance.md:5"),
        ("2026-07-31", "henley/attendance.md:3"),
    ]


def test_the_pieces_add_on_is_found_when_it_is_beside_this_one():
    beside = (HERE.parent / "pieces" / "pieces.py").is_file()
    got = cu.pieces()
    assert (got is not None) == beside
    if beside:
        assert got.__file__ == str(HERE.parent / "pieces" / "pieces.py")


def test_a_box_of_sources_is_read_in_each_place_under_its_name(tmp_path):
    """A box laid with --from reads its files where they are kept: a folder's
    and a list's, each place's paths under its name, never a traceback."""
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "notes.md").write_text("Dentist 2026-10-30.\n")
    (b / "car.txt").write_text("Rego due 2026-11-03.\n")
    (b / "far.txt").write_text("Far off: 2027-01-01.\n")
    (tmp_path / "b.txt").write_text("b/car.txt\n")
    bx = tmp_path / "box"
    init = run(str(KERNEL), "init", "--box", str(bx), "--from", f"a={a}",
               "--from", f"b=@{tmp_path / 'b.txt'}", "--key", str(tmp_path / "k"),
               *NOW)  # fmt: skip
    assert init.returncode == 0, init.stderr
    got = run(str(HERE / "coming_up.py"), "--box", str(bx), *NOW)
    assert got.returncode == 0 and "Traceback" not in got.stderr
    assert got.stdout.splitlines() == [
        "coming-up: populated, 2 dated lines between 2026-10-23 and 2026-11-06, the next on 2026-10-30",
        "## 2026-10-30",
        "  a/notes.md:1  Dentist 2026-10-30.",
        "## 2026-11-03",
        "  b/car.txt:1   Rego due 2026-11-03.",
    ]
