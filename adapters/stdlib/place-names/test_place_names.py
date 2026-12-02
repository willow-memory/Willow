"""place-names's tests: a place is known by what the files do with a name
(a place's field, a region's capitals, held or moved in it, in it with a
place after the comma), capitalized more often than not, no month or
weekday; every line naming it is a mention."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("place_names", HERE / "place_names.py")
pn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pn)
NOW = ["--now", "2026-12-02T00:00:00Z"]


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "place_names.py"), *argv],
        capture_output=True,
        text=True,
    )


def box(tmp_path: Path, files: dict) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir(parents=True)
    for name, text in files.items():
        (pile / name).write_text(text)
    b = tmp_path / "box"
    got = subprocess.run(
        [sys.executable, str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
         "--key", str(tmp_path / "k"), *NOW],
        capture_output=True, text=True,
    )  # fmt: skip
    assert got.returncode == 0, got.stderr
    return b


def pile_of(**files: str) -> list[dict]:
    return [{"path": name, "line": 1, "text": text} for name, text in files.items()]


def test_a_bad_command_line_is_refused_and_names_the_script(tmp_path):
    for args in ([], ["--box"], ["--box", "x", "a", "b"], ["--box", "x", "-q"]):
        got = run(*args)
        assert got.returncode == 2 and "place_names.py" in got.stderr, args
    got = run("--box", str(tmp_path))
    assert got.returncode == 2 and "not a kernel box" in got.stderr


def test_a_field_that_holds_a_place_names_one():
    text = (
        "city: Las Vegas\nstate_province: Utah\nvenue: Paliza\nhome-town: St. Louis\n"
    )
    assert pn.places(pile_of(a=text)) == {"las vegas", "utah", "paliza", "st. louis"}
    for line in ("country: US\n", "city: null\n", "placeholder: Moab\n",
                 "title: Moab Rally\nnot a city: Moab\n", "Smallstate: Moab\n"):  # fmt: skip
        assert pn.places(pile_of(a=line)) == set(), line


def test_a_region_s_capitals_and_held_or_moved_name_a_place():
    for text, where in [
        ("Camp Scoot, Jemez Mountains, NM. Annual rally.\n", {"jemez mountains"}),
        ("TBD, to be hosted in Paliza, with Arizona maybe.\n", {"paliza"}),
        ("Held at Boffi Scooters in Bellingham.\n", {"boffi scooters"}),
        ("She moved to Tucson last year.\n", {"tucson"}),
        ("we lived near the Ozark Mountains\n", {"ozark mountains"}),
        ("Based in Mt. Hood Village\n", {"mt. hood village"}),
    ]:
        assert pn.places(pile_of(a=text)) == where, text
    for text in ("9 Lives at the End of Days\n", "moved to Wed. REBOOK\n",
                 "Held in March\n", "moved to Sept\n", "he moved to me\n"):  # fmt: skip
        assert pn.places(pile_of(a=text)) == set(), text


def test_in_a_name_with_a_place_after_the_comma_is_a_place():
    pile = pile_of(
        a="Hosted by Ogden, Utah, organized by Fat Bastard.\n", b="state: Utah\n"
    )
    assert pn.places(pile) == {"ogden", "utah"}
    title = "Boston Stranglers - Up in Smoke, Down in Flames\n"
    assert pn.places(pile_of(a=title)) == set(), "no place after the comma"
    assert pn.places(pile_of(a="Hosted by Ogden, Utah.\n")) == set()


def test_a_place_written_lowercase_more_often_or_in_code_is_none():
    assert (
        pn.places(pile_of(a="city: Grange\n", b="the grange\ngrange hall\n")) == set()
    )
    assert pn.places(pile_of(**{"a.py": "# moved to Tucson\n"})) == set()
    assert pn.places(
        pile_of(**{"a.md": "moved to Tucson\n", "b.py": "tucson = 1\n"})
    ) == {"tucson"}


def test_the_list_comes_most_mentioned_first_and_a_place_is_asked_whole(tmp_path):
    b = box(tmp_path, {
        "a.md": "2003-04-12 Held in Moab, rode to San Luis Obispo.\n",
        "b.md": "2014-05-03 Back in moab.\nMoved to San Luis Obispo in 2004\n",
        "c.md": "Moab again\n",
    })  # fmt: skip
    got = run("--box", str(b))
    assert got.returncode == 0, got.stderr
    lines = got.stdout.splitlines()
    assert lines[0] == "    3  Moab             in 3 files, 2003-04-12 to 2014-05-03"
    assert lines[1].startswith("    2  San Luis Obispo  in 2 files")
    assert lines[-1] == "2 places, by what the files do with a name"
    got = run("--box", str(b), "san  LUIS obispo")
    assert got.returncode == 0
    assert got.stdout.endswith('2 mentions of "San Luis Obispo" in 2 files\n')
    got = run("--box", str(b), "Gotham")
    assert got.returncode == 42 and '"Gotham"' in got.stdout


def test_json_gives_every_place_as_one_report(tmp_path):
    b = box(tmp_path, {"a.md": "2003-04-12 Held in Moab.\nMoab\n"})
    doc = json.loads(run("--box", str(b), "--json").stdout)
    assert doc["addon"] == "place-names" and doc["state"] == "populated"
    assert doc["said"] == "1 place, by what the files do with a name"
    assert [r["where"] for r in doc["groups"][0]["rows"]] == ["a.md:1", "a.md:2"]
    doc = json.loads(run("--box", str(b), "moab", "--json").stdout)
    assert [g["name"] for g in doc["groups"]] == ["Moab"]


def test_nowhere_escalates(tmp_path):
    b = box(tmp_path, {"a.md": "Nothing here but words.\n"})
    got = run("--box", str(b))
    assert got.returncode == 42 and "written the way a place is" in got.stdout
    doc = json.loads(run("--box", str(b), "--json").stdout)
    assert (doc["state"], doc["groups"]) == ("empty", [])


def test_places_mentioned_as_often_come_in_order_of_name(tmp_path):
    b = box(tmp_path, {"a.md": "moved to Tucson\nmoved to Boise\nHeld in Austin\n"})
    got = run("--box", str(b))
    assert [ln.split()[1] for ln in got.stdout.splitlines()[:3]] == [
        "Austin",
        "Boise",
        "Tucson",
    ]
