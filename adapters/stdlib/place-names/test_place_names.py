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
        (pile / name).parent.mkdir(parents=True, exist_ok=True)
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


def test_older_records_shapes_name_a_place_and_a_title_names_a_person():
    for text, where in [
        ("Of the parish of St. Mary Matfelon, was indicted.\n", {"st. mary matfelon"}),
        ("Freemen of the City of London.\n", {"london"}),
        ("Messrs. Caldecott's, of Cheapside, upon the roof.\n", {"cheapside"}),
        ("I live in Drury-lane, by the market.\n", {"drury lane"}),
        ("my lodgings in East-Smithfield to Butcher-row\n", {"east smithfield"}),
        ("A Poulterer residing in Honey-Lane-Market.\n", {"honey lane market"}),
        ("She lives at Mr. Evans, in William Street.\n", set()),
        ("we lodged in the Square that night\n", set()),
        ("the picnic will be held in the Church hall\n", set()),
        ("He lived in Tucson-based lodgings.\n", set()),
        ("John Smith, of course, came.\n", set()),
    ]:
        assert pn.places(pile_of(a=text)) == where, text
    both = pile_of(a="I live in Drury-lane.\n", b="lodged in Drury Lane\n")
    assert pn.places(both) == {"drury lane"}, "one place, either spelling"


def test_in_a_name_with_a_place_after_the_comma_is_a_place():
    pile = pile_of(
        a="Hosted by Ogden, Utah, organized by Fat Bastard.\n", b="state: Utah\n"
    )
    assert pn.places(pile) == {"ogden", "utah"}
    title = "Boston Stranglers - Up in Smoke, Down in Flames\n"
    assert pn.places(pile_of(a=title)) == set(), "no place after the comma"
    assert pn.places(pile_of(a="Hosted by Ogden, Utah.\n")) == set()


def test_a_directorys_entries_give_the_streets_they_live_on_and_near():
    """As the Flushing directory of 1885 is scanned: a number before the
    street, misread or not, and a street near or at a corner."""
    text = ("Kenna Patrick, h Hamilton cor Sylvester\n"
            "Kenna John, laborer, h 4 Hamilton nr Sylvester\n"
            "Cuffee Calvin, waiter, h 151 New Locust\n"
            "Duffy Bridget, widow Michael, h Go New Locust\n"
            "Graham James Yarnum, h Hillside ave nr Jamai-\n"
            "Graham Ann, h Hillside ave nr Jamai-\n"
            "Lanton Thomas, laborer, h Hillside ave Kjp\n")  # fmt: skip
    assert pn.places(pile_of(a=text)) == {
        "hamilton", "sylvester", "new locust", "hillside",
    }  # fmt: skip
    # one entry's street is a scan's misreading as often as a street; a
    # line that is no entry gives none
    assert pn.places(pile_of(a="Kenna Patrick, h Hamilton cor Sylvester\n")) == set()
    assert pn.places(pile_of(a="the h 4 Hamilton\nthe h 4 Hamilton\n")) == set()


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


GEO = [
    {"n": "Moab Rally", "lat": 38.57, "lng": -109.55, "c": "Moab", "st": "Utah"},
    {"n": "Moab again", "lat": 38.58, "lng": -109.54, "c": "Moab", "st": "Utah"},
    {"n": "Ogden 30th", "lat": 41.22, "lng": -111.97, "c": "Ogden", "st": "Utah"},
    {
        "n": "Windy",
        "latitude": 41.88,
        "longitude": -87.63,
        "c": "Chicago",
        "st": "Illinois",
    },
    {"n": "Windy 2", "lat": 41.88, "lon": -87.63, "st": "Illinois"},
    {"n": "no point", "c": "Tucson"},
    {"n": "a flag", "lat": True, "lng": 1, "c": "Tucson"},
]
TEXT = "city: Moab\ncity: Ogden\nstate: Utah\ncity: Chicago\nstate: Illinois\ncity: Tucson\n"


def test_a_place_gets_its_points_center_and_a_wide_or_holding_one_is_a_region():
    recs = [(xy, w) for xy, w in pn.records_of(GEO)]
    at = pn.located({"moab", "ogden", "utah", "chicago", "illinois", "tucson"}, recs)
    assert at == {
        "moab": "at 38.5750, -109.5450 (2 points)",
        "ogden": "at 41.2200, -111.9700 (1 point)",
        "utah": "a region: 3 points across 360 km",
        "chicago": "at 41.8800, -87.6300 (1 point)",
        "illinois": "a region: 2 points, holding Chicago's",
    }, "Tucson has no point: one record has none, the other a flag"
    # the same records can't tell two places apart: both get the point
    same = pn.located({"a", "b"}, [((1.0, 2.0), ["A", "B"])])
    assert same == {
        "a": "at 1.0000, 2.0000 (1 point)",
        "b": "at 1.0000, 2.0000 (1 point)",
    }
    assert round(pn.km((0, 0), (0, 1))) == 111


def test_at_reads_geojson_points_and_the_box_prints_them(tmp_path):
    geo = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-109.55, 38.57]},
         "properties": {"city": "Moab", "n": 3}},
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
         "properties": {"city": "Ogden"}},
    ]}  # fmt: skip
    f = tmp_path / "geo.json"
    f.write_text(json.dumps(geo))
    b = box(tmp_path, {"a.md": "city: Moab\ncity: Ogden\nMoab\n"})
    got = run("--box", str(b), "--at", str(f))
    assert got.returncode == 0, got.stderr
    assert got.stdout.splitlines()[:2] == [
        "    2  Moab   in 1 file; at 38.5700, -109.5500 (1 point)",
        "    1  Ogden  in 1 file",
    ]
    got = run("--box", str(b), "moab", "--at", str(f))
    assert got.stdout.startswith("geo.json: at 38.5700, -109.5500 (1 point)\n")
    doc = json.loads(run("--box", str(b), "--json", "--at", str(f)).stdout)
    assert doc["groups"][0]["rows"][0] == {
        "where": "geo.json",
        "what": "at 38.5700, -109.5500 (1 point)",
    }
    assert doc["groups"][1]["rows"][0]["where"] == "a.md:2", "Ogden has no point"


def test_at_refuses_a_file_with_no_point(tmp_path):
    b = box(tmp_path, {"a.md": "city: Moab\n"})
    for name, text in [("none.json", "[]"), ("bad.json", "{not json"),
                       ("obj.json", '{"lat": 1, "lng": 2}'), ("nan.json", '[{"lat": NaN, "lng": 1}]')]:  # fmt: skip
        (tmp_path / name).write_text(text)
        got = run("--box", str(b), "--at", str(tmp_path / name))
        assert got.returncode == 2 and "refused: --at" in got.stderr, name
    for args in (
        ["--at", str(tmp_path / "missing.json")],
        ["--at", ""],
        ["--at", "a", "--at", "b"],
    ):
        got = run("--box", str(b), *args)
        assert got.returncode == 2, args


REGIONS = """# the scene's
United States = US
  West Coast
    California = CA
      Inland Empire
        Temecula
        Oak Glen
      Bay Area
        Oakland   # Oakland's
"""
RALLIES = {
    "a.txt": "title: Temecula Ride - 2003\ncity: Temecula\n",
    "b.txt": "title: Apple Ride\nOn up to Oak Glen for pie.\n",
    "c.txt": "title: Plastico\ncity: Oakland\ncountry: US\n",
    "d.txt": "Nothing for us here, or in Co. stores.\n",
    "e.txt": "[1]\n2003/06/temecula\nTemecula Ride - 2003\nhttp://x.net/temecula/\n",
}


def test_a_regions_list_says_where_each_place_on_it_is(tmp_path):
    (tmp_path / "regions.txt").write_text(REGIONS)
    got = run(
        "--box", str(box(tmp_path, RALLIES)), "--regions", str(tmp_path / "regions.txt")
    )
    assert got.stdout.splitlines() == [
        "    8  United States  in 4 files",
        "    7  California     in 4 files; in West Coast, United States",
        "    7  West Coast     in 4 files; in United States",
        "    6  Inland Empire  in 3 files; in California, West Coast, United States",
        "    5  Temecula       in 2 files; in Inland Empire, California, West Coast,"
        " United States",
        "    1  Bay Area       in 1 file; in California, West Coast, United States",
        "    1  Oak Glen       in 1 file; in Inland Empire, California, West Coast,"
        " United States",
        "    1  Oakland        in 1 file; in Bay Area, California, West Coast,"
        " United States",
        "8 places, by what the files do with a name",
    ]  # "US" once, in capitals; "for us" and "Co." not at all


def test_a_region_named_gives_every_line_of_the_places_under_it(tmp_path):
    (tmp_path / "regions.txt").write_text(REGIONS)
    got = run("--box", str(box(tmp_path, RALLIES)), "inland empire",
              "--regions", str(tmp_path / "regions.txt"))  # fmt: skip
    lines = got.stdout.splitlines()
    assert [ln.split()[1] for ln in lines[:-1]] == [
        "a.txt:1", "a.txt:2", "b.txt:2", "e.txt:2", "e.txt:3", "e.txt:4"
    ]  # fmt: skip
    assert lines[-1] == '6 mentions of "Inland Empire" in 3 files'


def test_short_names_in_capitals_are_matched_only_in_capitals():
    shape = pn.capitals("US = U.S.\nColorado = CO\nOregon = Oregon State\n")
    assert sorted(shape) == ["co", "u.s.", "us"]
    assert shape["us"].search("country: US") and not shape["us"].search("for us")
    assert shape["co"].search("Denver, CO") and not shape["co"].search("Scooter Co.")
    assert not shape["us"].search("U.S.") and shape["u.s."].search("in the U.S.")


def test_a_short_name_is_four_letters_at_most_in_capitals():
    shape = pn.capitals("Nevada = NEVA\nVermont = VERMT\n")
    assert sorted(shape) == ["neva"]  # VERMT is a word, in any case


def test_a_place_on_the_list_is_shown_as_the_list_writes_it(tmp_path):
    (tmp_path / "r.txt").write_text("Mid-Atlantic\n  Beaver Run\n")
    b = box(tmp_path, {"a.txt": "title: ESRA\ncity: Beaver Run\n"})
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"))
    assert got.stdout.splitlines()[:2] == [
        "    1  Beaver Run    in 1 file; in Mid-Atlantic",
        "    1  Mid-Atlantic  in 1 file",
    ]
    got = run("--box", str(b), "mid-atlantic", "--regions", str(tmp_path / "r.txt"))
    assert got.stdout.splitlines()[-1] == '1 mention of "Mid-Atlantic" in 1 file'
    got = run("--box", str(b), "--json", "--regions", str(tmp_path / "r.txt"))
    assert [g["name"] for g in json.loads(got.stdout)["groups"]] == [
        "Beaver Run",
        "Mid-Atlantic",
    ]


def test_each_place_on_the_list_gets_a_file_a_passage_a_record(tmp_path):
    (tmp_path / "regions.txt").write_text(REGIONS)
    out = tmp_path / "places"
    out.mkdir()
    b = box(tmp_path, RALLIES)
    got = run(
        "--box", str(b), "--regions", str(tmp_path / "regions.txt"), "--to", str(out)
    )
    assert got.returncode == 0
    assert got.stdout == f"wrote 4 places on the list to {out}\n"
    assert sorted(p.name for p in out.iterdir()) == [
        "Oak Glen.txt",
        "Oakland.txt",
        "Temecula.txt",
        "United States.txt",
    ]  # a region the files never name itself has no file; its places carry it
    assert (out / "Temecula.txt").read_text() == (
        "Temecula, in Inland Empire, California, West Coast, United States: "
        "Temecula Ride - 2003  (a.txt:1)\n"
    )  # e.txt's copy of the same ride is the same name, so not again
    assert (out / "Oak Glen.txt").read_text() == (
        "Oak Glen, in Inland Empire, California, West Coast, United States: "
        "Apple Ride, by \u201cOn up to Oak Glen for pie.\u201d  (b.txt:2)\n"
    )
    assert (out / "United States.txt").read_text() == (
        "United States: Plastico, by \u201ccountry: US\u201d  (c.txt:3)\n"
    )
    (b.parent / "pile" / "places").mkdir()
    for f in out.iterdir():  # read back by the box, as a runtime mirrors it in
        (b.parent / "pile" / "places" / f.name).write_text(f.read_text())
    again = tmp_path / "again"
    again.mkdir()
    run("--box", str(b), "--regions", str(tmp_path / "regions.txt"), "--to", str(again))
    assert sorted(p.name for p in again.iterdir()) == sorted(
        p.name for p in out.iterdir()
    )
    for f in out.iterdir():  # its own lines are not taken for new passages
        assert (again / f.name).read_text() == f.read_text()


TWO = """United States = US
  New York
    Syracuse
  Utah
    Syracuse
    Antelope Island
  Ohio
    Gambier
Canada
  Ontario
"""
TOWNS = {
    "s1.txt": "title: Antelope Island ride\ncity: Syracuse\nstate_province: Utah\n",
    "s2.txt": "title: Salt City Run\ncity: Syracuse\n",
    "g.txt": "title: Gambier mini-rally 2002\ncity: Gambier\n"
    "state_province: Ontario\ncountry: Canada\n",
}


def test_a_name_in_two_places_is_where_its_record_says_or_both(tmp_path):
    (tmp_path / "r.txt").write_text(TWO)
    b = box(tmp_path, TOWNS)
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"))
    assert got.stdout.splitlines() == [
        "    3  United States    in 1 file",  # Gambier's record says Canada
        "    3  Utah             in 1 file; in United States",
        "    2  Canada           in 1 file",
        "    2  Gambier          in 1 file; in Ohio, United States;"
        " 2 lines the record puts elsewhere",
        "    2  Syracuse         in 2 files; in New York or Utah",
        "    1  Antelope Island  in 1 file; in Utah, United States",
        "    1  Ontario          in 1 file; in Canada",
        "7 places, by what the files do with a name",
    ]  # no Ohio, no New York: no record puts a line there
    out = tmp_path / "out"
    out.mkdir()
    run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "--to", str(out))
    assert (out / "Syracuse.txt").read_text() == (
        "Syracuse, in Utah, United States: Antelope Island ride,"
        " by \u201ccity: Syracuse\u201d  (s1.txt:2)\n\n"
        "Syracuse, in New York or Utah: Salt City Run,"
        " by \u201ccity: Syracuse\u201d  (s2.txt:2)\n"
    )
    assert (out / "Gambier.txt").read_text() == (
        "Gambier, in Ohio, United States by the list, Ontario, Canada by the"
        " record: Gambier mini-rally 2002  (g.txt:1)\n"
    )
    assert not (out / "Ohio.txt").exists()


def test_the_longer_name_on_the_list_wins_and_a_record_that_settles_it(tmp_path):
    (tmp_path / "r.txt").write_text(
        "Virginia\nWest Virginia\n  Summit Point\nNew York\n  Niagara Falls\n"
        "Canada\n  Ontario\n    Niagara Falls\n"
    )
    b = box(tmp_path, {
        "a.txt": "[1]\nNiagara Falls - 2003\n",  # an index: no field says where
        "b.txt": "title: Niagara Falls - 2003\ncity: Niagara Falls\n"
                 "state_province: Ontario\n",
        "c.txt": "title: Summit Point\nstate_province: West Virginia\n",
    })  # fmt: skip
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"))
    assert "Virginia " not in got.stdout.replace("West Virginia", "")
    out = tmp_path / "out"
    out.mkdir()
    run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "--to", str(out))
    assert (out / "Niagara Falls.txt").read_text() == (
        "Niagara Falls, in Ontario, Canada: Niagara Falls - 2003  (b.txt:1)\n"
    )
    assert not (out / "Virginia.txt").exists()
    assert pn.inside_none("virginia", "Virginia, not West Virginia", ["west virginia"])


def test_a_record_that_says_otherwise_is_not_hidden_by_one_that_says_nothing(
    tmp_path,
):
    (tmp_path / "r.txt").write_text("Ohio\n  Gambier\nCanada\n  Ontario\n")
    b = box(tmp_path, {
        "a.txt": "[1]\nGambier mini-rally 2002\n",
        "b.txt": "title: Gambier mini-rally 2002\ncity: Gambier\n"
                 "state_province: Ontario\n",
    })  # fmt: skip
    out = tmp_path / "out"
    out.mkdir()
    run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "--to", str(out))
    assert (out / "Gambier.txt").read_text() == (
        "Gambier, in Ohio by the list, Ontario by the record:"
        " Gambier mini-rally 2002  (b.txt:1)\n"
    )


def test_one_place_written_is_one_place(tmp_path):
    (tmp_path / "r.txt").write_text("Utah\n  Moab\n")
    out = tmp_path / "out"
    out.mkdir()
    got = run("--box", str(box(tmp_path, {"a.txt": "title: Moab\ncity: Moab\n"})),
              "--regions", str(tmp_path / "r.txt"), "--to", str(out))  # fmt: skip
    assert got.stdout == f"wrote 1 place on the list to {out}\n"


def test_a_region_field_and_a_title_say_where_a_record_is():
    says = pn.records_say(
        [{"path": "a", "line": 1,
          "text": "state: Ohio\ncountry: us\ncity: Utah\n"},
         {"path": "a", "line": 9, "text": "Province of origin: CA\n"},
         {"path": "b", "line": 1, "text": "title: Gambier mini-rally\ncountry: CA\n"}],
        {"ohio": "ohio", "us": "united states", "utah": "utah", "ca": "california",
         "gambier": "gambier"},
        pn.capitals("US\nCA\n"),
    )  # fmt: skip
    assert says == {
        "a": [(1, 3, {"ohio"}, {"utah"}), (9, 9, {"california"}, set())],
        "b": [(1, 2, {"california"}, {"gambier"})],
    }


def test_regions_and_to_are_refused_when_they_cant_be_kept(tmp_path):
    b = box(tmp_path, RALLIES)
    (tmp_path / "twice.txt").write_text("California\n  Oakland\n  Oakland\n")
    got = run("--box", str(b), "--regions", str(tmp_path / "twice.txt"))
    assert (
        got.returncode == 2 and "line 3: Oakland is on the list already" in got.stderr
    )
    (tmp_path / "theirs.txt").write_text("Ohio = OH\nOklahoma = OH\n")
    got = run("--box", str(b), "--regions", str(tmp_path / "theirs.txt"))
    assert got.returncode == 2 and "line 2: OH is another place's name" in got.stderr
    (tmp_path / "r.txt").write_text(REGIONS)
    for to in (tmp_path / "nowhere", tmp_path / "pile"):
        got = run(
            "--box", str(b), "--regions", str(tmp_path / "r.txt"), "--to", str(to)
        )
        assert got.returncode == 2 and "apart from what the box reads" in got.stderr
    assert run("--box", str(b), "--to", str(tmp_path)).returncode == 2
    assert run("--box", str(b), "--regions", str(tmp_path / "none.txt")).returncode == 2


#: weird data from weird places: a rally's record, a tree, a grandmother's
#: story, a contacts list, notes; every place in it lands somewhere said
TANGLE = {
    "contacts.csv.txt": "name,city,state,zip\nPat Novak,Seward,NE,68434\nLee Ortiz,Ciudad de México,CDMX,\n",
    "grandma.txt": "Grandma Marie always said the family came over from Tabor in Bohemia and\nsettled out past Milford. Frank's people were from Milford, Iowa, not our\nMilford. Papa Josef is buried at Saint John's in Seward.\n",
    "notes.txt": "Mail to 123 Main St, Seward, NE 68434.\n#moab #seward\nsee moab.example.com and photos/Moab 2003/IMG_0001.jpg\nTrip: Côte d'Ivoire, then Abidjan.\n",
    "rallies.txt": "title: Scoot Moab - 2004\ncity: Moab\nstate_province: UT\nRiders came from Philly, NYC and SoCal; a few drove up from Vegas.\nWe met in St Louis the year before, then Saint Louis again, then St. Louis.\nFort Collins crew, Ft. Collins again, and the Mt. Hood ride.\nParty in Washington, D.C. after, or DC, whatever.\nMOAB WAS HOT. moab is also a word some people lowercase.\n",
    "tree/family.ged.txt": "Anna Kral (@I1@): born 12 MAR 1871 in Milford, Seward, Nebraska, USA; died 1940 in Seward, Seward, Nebraska, USA.\nJosef Kral (@I2@): born ABT 1865 in Tábor, Bohemia, Austria-Hungary; died 1931 in SEWARD, NEBRASKA.\nMarie Kral (@I3@): born 1895 in Milford, Seward Co., NE; died 1970 in USA, Nebraska, Lancaster, Lincoln.\nFrank Hrbek (@I4@): born 1890 in Milford, Iowa; died prob. Milford?, Iowa.\nRosa Kral (@I5@): born 1899 in [Milford], , Nebraska; buried in Saint John's Cemetery, Seward Twp., Seward Co., Nebraska.\nKarel Kral (@I6@): born 1850 in Unknown; died at sea.\n",
}
TANGLE_LIST = "United States = USA = US\n  Pennsylvania\n    Philadelphia\n  New York\n    New York City\n  California\n    Southern California\n  Nevada\n    Las Vegas\n  Missouri\n    St. Louis\n  Colorado\n    Fort Collins\n  Oregon\n    Mount Hood\n  District of Columbia = DC = Washington D.C.\n  Utah = UT\n    Moab\n  Nebraska = NE\n    Seward County\n      Seward\n      Milford\n    Lancaster County\n      Lincoln\n  Iowa\n    Milford\nAustria-Hungary\n  Bohemia\n    Tabor\nMexico\n  Mexico City\nCôte d'Ivoire\n  Abidjan\n"


def tangle(tmp_path):
    (tmp_path / "r.txt").write_text(TANGLE_LIST)
    b = box(tmp_path, TANGLE)
    return b, ["--regions", str(tmp_path / "r.txt")]


def test_each_spelling_of_a_place_is_the_place(tmp_path):
    b, lst = tangle(tmp_path)
    got = run("--box", str(b), *lst).stdout.splitlines()
    rows = {r.split("  in ")[0].split(maxsplit=1)[1].strip(): r for r in got[:-1]}
    assert "St Louis" not in rows and "Saint Louis" not in rows
    assert rows["St. Louis"].startswith("    1  St. Louis")  # one line, three ways
    assert rows["Tabor"].startswith("    2  Tabor")  # "Tábor" and "Tabor"
    assert rows["Mount Hood"].startswith("    1  Mount Hood")  # "Mt. Hood"
    assert "Unknown" not in rows  # "born 1850 in Unknown"
    assert rows["Milford"].endswith("in Seward County or Iowa; 2 lines not sure")
    assert "elsewhere" not in "".join(got)  # a passage's state is its own place's


def test_a_chain_beside_a_name_settles_which_and_a_doubt_is_kept(tmp_path):
    b, lst = tangle(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    run("--box", str(b), *lst, "--to", str(out))
    got = [ln.split(": ", 1)[0] + "  " + ln.rsplit("(", 1)[1]
           for ln in (out / "Milford.txt").read_text().split("\n\n")]  # fmt: skip
    assert got == [
        "Milford, in Seward County or Iowa  grandma.txt:2)",
        "Milford, in Seward County or Iowa  grandma.txt:3)",
        "Milford, in Seward County, Nebraska, United States  tree/family.ged.txt:1)",
        "Milford, in Seward County, Nebraska, United States  tree/family.ged.txt:3)",
        "Milford (not sure), in Iowa, United States  tree/family.ged.txt:4)",
        "Milford (not sure), in Seward County, Nebraska, United States"
        "  tree/family.ged.txt:5)\n",
    ]  # "Milford, Iowa"; "Seward Co., NE"; "prob. Milford?"; "[Milford], , Nebraska"
    assert (
        (out / "Lincoln.txt")
        .read_text()
        .startswith("Lincoln, in Lancaster County, Nebraska, United States: Marie Kral")
    )  # "USA, Nebraska, Lancaster, Lincoln", written biggest first


def test_a_tree_drafts_its_own_list_and_a_list_hears_what_it_lacks(tmp_path):
    b, lst = tangle(tmp_path)
    got = run("--box", str(b), "--draft")
    assert got.returncode == 0
    assert got.stdout.split("\n\n")[0].splitlines()[:7] == [
        "Austria-Hungary",
        "  Bohemia",
        "    Tábor",
        "Iowa",
        "  Milford",
        "NE",
        "  Seward",
    ]
    assert "USA\n  Nebraska\n    Lancaster\n      Lincoln\n" in got.stdout
    got = run("--box", str(b), *lst, "--draft")
    assert got.stdout == (
        "United States = USA  # on your list\n"
        "  Nebraska = NE  # on your list\n"
        "    Seward Co  # on your list\n"
        "      Seward Twp\n"
        "        Saint John's Cemetery\n"
        "\n"
        "# seen as places, in no chain: where is each?\n"
        "Saint John's\n"
    )
    assert run("--box", str(b), "--draft", "--json").returncode == 2


def test_the_list_says_which_end_of_a_chain_is_the_big_one(tmp_path):
    (tmp_path / "r.txt").write_text("Nebraska\n  Lincoln\n")
    b = box(tmp_path, {"a.txt": "Died in Nebraska, Lancaster County, Lincoln.\n"})
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "--draft")
    assert got.stdout == (
        "Nebraska  # on your list\n  Lancaster County\n    Lincoln  # on your list\n"
    )  # nothing else says which end is which: the list does


def test_a_comma_list_of_stops_is_no_chain(tmp_path):
    b = box(tmp_path, {"a.txt": "Born in Manila, La Union, and Vigan.\n"})
    got = run("--box", str(b), "--draft")
    assert got.stdout == "\n# seen as places, in no chain: where is each?\nManila\n"


#: a family's places in their own languages and scripts
TONGUES = {
    "es.txt": "Abuela nació en Ciudad de México en 1902.\n",
    "fr.txt": "Né à Trois-Rivières, Québec, en 1888. Rallye à Saint-Étienne.\n",
    "de.txt": "Geboren in Frankfurt am Main, 1870.\n",
    "pl.txt": "Urodzony w Krakowie w 1890.\n",
    "ru.txt": "Родился в Москве в 1901 году.\n",
    "ar.txt": "ولد في القاهرة سنة 1910.\n",
}
TONGUES_LIST = """Mexico
  Mexico City = Ciudad de México
Canada
  Quebec = Québec
    Trois-Rivières
France
  Saint-Étienne
Germany
  Frankfurt am Main
Poland
  Kraków = Krakowie
Russia
  Moscow = Москва = Москве
Egypt
  Cairo = القاهرة
"""


def test_a_place_in_its_own_language_and_script_is_on_the_list(tmp_path):
    (tmp_path / "r.txt").write_text(TONGUES_LIST)
    b = box(tmp_path, TONGUES)
    lst = ["--regions", str(tmp_path / "r.txt")]

    def placed(*more):
        got = run("--box", str(b), *lst, *more).stdout.splitlines()[:-1]
        return {r.split("  in ")[0].split(maxsplit=1)[1].strip() for r in got}

    leaves = {"Mexico City", "Trois-Rivières", "Saint-Étienne", "Kraków",
              "Moscow", "Cairo"}  # fmt: skip
    assert leaves <= placed()  # a hyphen's two words, a script with no capitals
    assert "Frankfurt am Main" not in placed()  # "am" is no English small word
    if (HERE.parent / "words-de").is_dir():  # German's is, where it's here
        assert "Frankfurt am Main" in placed("--lang", "de")
    else:  # copied alone: said, not guessed
        got = run("--box", str(b), *lst, "--lang", "de")
        assert got.returncode == 2 and "no words add-on for 'de'" in got.stderr
    got = run("--box", str(b), *lst, "--lang", "xx")
    assert got.returncode == 2 and "no words add-on for 'xx'" in got.stderr
    assert run("--box", str(b), "--lang", "").returncode == 2


def test_a_record_of_fields_with_no_title_is_one_thing(tmp_path):
    (tmp_path / "r.txt").write_text("Utah\n  Moab\n")
    out = tmp_path / "out"
    out.mkdir()
    pile = {"a.txt": "name: Ann Lee\ncity: Moab\nburied: Moab\n"}
    got = run("--box", str(box(tmp_path, pile)),
              "--regions", str(tmp_path / "r.txt"), "--to", str(out))  # fmt: skip
    assert got.returncode == 0, got.stderr
    assert (out / "Moab.txt").read_text() == "Moab, in Utah: city: Moab  (a.txt:2)\n"


#: a shoebox: a family tree file, a members' table, a scan and some chat
SHOEBOX = {
    "tree.ged": "0 @I1@ INDI\n1 BIRT\n2 DATE ABT 1851\n"
    "2 PLAC Gambier, Knox, Ohio, USA\n",
    "members.csv": "name,city,state,scooter\nDeb K,Columbus,OH,PX200\n",
    "scan.txt": "We left Co1umbus at dawn and reached Cincinatti by noon.\n",
    "chat.txt": "riding down from columbus lol\n"
    "We should paris down the route.\nLexington Ave is in NYC.\n"
    "Grandpa was born in Peru, Ind. in 1902.\n",
}
SHOEBOX_LIST = (
    "United States = USA\n  Ohio = OH\n    Columbus\n    Cincinnati\n"
    "    Lexington\n  Indiana = Ind.\n    Peru\nFrance\n  Paris\n"
)


def test_a_family_tree_file_says_where_with_no_list(tmp_path):
    b = box(tmp_path, SHOEBOX)
    got = run("--box", str(b))
    assert "Gambier" in got.stdout and "Knox" in got.stdout
    draft = run("--box", str(b), "--draft").stdout
    assert "USA\n  Ohio\n    Knox\n      Gambier\n" in draft
    assert "PX200" not in draft  # a table's row is no chain


def test_a_word_a_name_is_written_as_is_the_place_and_no_other(tmp_path):
    (tmp_path / "r.txt").write_text(SHOEBOX_LIST)
    b = box(tmp_path, SHOEBOX)
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt")).stdout
    assert "Paris" not in got  # "paris down the route"
    assert "Lexington" not in got  # a street's name
    assert "Ind " not in got and "Peru" in got  # "Ind." is Indiana
    col = run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "Columbus")
    assert "chat.txt:1" in col.stdout  # lowercase, where nothing is capitalized
    assert "members.csv:2" in col.stdout
    assert pn.a_place_here("moab", "Back in moab.")
    assert not pn.a_place_here("baltimore", "Baltimore Ave")
    assert pn.a_place_here("baltimore", "Baltimore St. Patrick's Day")


def test_a_draft_asks_after_a_name_spelled_nearly_as_one_on_the_list(tmp_path):
    (tmp_path / "r.txt").write_text(SHOEBOX_LIST + "Canada\n")
    pile = {**SHOEBOX, "more.txt": "Canadian riders. Columbus's best.\n"}
    draft = run("--box", str(box(tmp_path, pile)), "--regions",
                str(tmp_path / "r.txt"), "--draft").stdout  # fmt: skip
    near = draft.split("the same place?\n", 1)[1]
    assert near == (
        "Co1umbus  # Columbus? (scan.txt:1)\nCincinatti  # Cincinnati? (scan.txt:1)\n"
    )


#: famous things in famous places, and a club's things in its own
FAMOUS = {
    "trip.txt": "We rode past the Golden Gate Bridge in San Francisco at dawn.\n"
    "Saw the Statue of Liberty in New York City from the ferry.\n"
    "The Liberty Bell in Philadelphia is smaller than you'd think.\n"
    "St. Louis's Gateway Arch was lit up when we rolled in.\n"
    "Seattle's Space Needle, then coffee.\n"
    "Big Ben in London, and the Eiffel Tower in Paris, on Grandma's postcards.\n",
    "rally.txt": "Everyone got the Gambier patch that year.\n"
    "The trophy from Gambier went to Deb.\n"
    "A scooter rally held in Gambier, in the Gambier area.\n"
    "Held in Paris. The Duluth Blister Run, in the United States 1390 photos.\n",
}
FAMOUS_LIST = (
    "United States = USA\n  California\n    San Francisco\n  New York\n"
    "    New York City\n  Pennsylvania\n    Philadelphia\n  Missouri\n"
    "    St. Louis\n  Washington\n    Seattle\n  Ohio\n    Gambier\n"
    "  Minnesota\n    Duluth\nFrance\n  Paris\nUnited Kingdom\n  London\n"
)


def test_a_places_things_famous_or_its_own(tmp_path):
    (tmp_path / "r.txt").write_text(FAMOUS_LIST)
    b = box(tmp_path, FAMOUS)
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "--things")
    assert got.returncode == 0, got.stderr
    assert got.stdout == (
        "  Gambier        patch, trophy, scooter rally\n"
        "  Duluth         Blister Run\n"
        "  London         Big Ben\n"
        "  New York City  Statue of Liberty\n"
        "  Paris          Eiffel Tower\n"
        "  Philadelphia   Liberty Bell\n"
        "  San Francisco  Golden Gate Bridge\n"
        "  Seattle        Space Needle\n"
        "  St. Louis      Gateway Arch\n"
        "9 places with things your files write as theirs\n"
    )


def test_a_word_first_in_its_sentence_is_no_places_thing(tmp_path):
    (tmp_path / "r.txt").write_text("Michigan\nNew York\n")
    b = box(tmp_path, {"a.txt": "Born in Michigan. While in New York, he wrote."
                                "\nWe saw Big Ben in New York. Wolverine Stadium in Michigan.\n"})  # fmt: skip
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "--things")
    assert got.stdout == (
        "  Michigan  Wolverine Stadium\n  New York  Big Ben\n"
        "2 places with things your files write as theirs\n"
    )


def test_a_regions_things_are_its_places_things(tmp_path):
    (tmp_path / "r.txt").write_text(FAMOUS_LIST)
    b = box(tmp_path, FAMOUS)
    got = run("--box", str(b), "--regions", str(tmp_path / "r.txt"),
              "California", "--things")  # fmt: skip
    assert got.stdout == (
        "    1  Golden Gate Bridge  trip.txt:1  (San Francisco)\n"
        "1 thing your files write as California's, or a place's in it\n"
    )
    us = run("--box", str(b), "--regions", str(tmp_path / "r.txt"), "usa", "--things")
    assert us.stdout.endswith(
        "your files write as United States', or a place's in it\n"
    )
    none = run(
        "--box", str(b), "--regions", str(tmp_path / "r.txt"), "Mars", "--things"
    )
    assert none.returncode == 42
    bad = run("--box", str(b), "--things", "--draft")
    assert bad.returncode == 2
