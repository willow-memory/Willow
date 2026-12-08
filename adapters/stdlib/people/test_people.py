"""people: a name is known by what the files do with it — capitalized more
often than not, doing a person's thing at least once, no month or weekday —
and every mention of one, in any case, is counted and cited."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("people", HERE / "people.py")
pp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pp)
NOW = ["--now", "2026-10-23T00:00:00Z"]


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


def pile_of(**files: str) -> list[dict]:
    return [{"path": name, "line": 1, "text": text} for name, text in files.items()]


def test_a_name_is_capitalized_more_often_than_not_and_does_a_persons_thing():
    pile = pile_of(a=(
        "Kati came by for the frames.\n"
        "Walked the loop. We walked again, walked far.\n"
        "Walked to the shed.\n"
        "saw kati at the market\n"
        "Kati said the hives look strong.\n"
    ))  # fmt: skip
    assert pp.persons(pile) == {"kati"}, (
        "Walked starts sentences, but walked outnumbers it; Kati stays capitalized"
    )


def test_speech_being_done_to_and_a_chats_speaker_all_count():
    assert pp.persons(pile_of(a="rang Priya about the quote\n")) == {"priya"}
    assert pp.persons(pile_of(a="[2026-01-02 09:00] Mags: the kettle's on\n")) == {
        "mags"
    }
    assert pp.persons(pile_of(a="Ferris left early.\n")) == {"ferris"}
    assert pp.persons(pile_of(a="A quiet morning on the water.\n")) == set()
    assert pp.persons(pile_of(a="Ballarat is lovely in spring.\n")) == set(), (
        "a town that does nothing is no one"
    )


def test_a_word_more_often_lowercase_is_no_one_even_acting():
    pile = pile_of(a="Rose came by with the ladder.\nthe rose bush\nrose early\n")
    assert pp.persons(pile) == set(), (
        "rose outnumbers Rose, so the files say it is a flower or a verb"
    )
    pile = pile_of(a="Rose came by.\nthe rose bush\n")
    assert pp.persons(pile) == {"rose"}, "a tie keeps the name"


def test_the_drill_down_lists_undated_mentions_last():
    pile = pile_of(**{
        "z.md": "Kati came by.\n",
        "a.md": "2026-01-02 met Kati\n",
    })  # fmt: skip
    found = pp.mentions(pile, pp.persons(pile))
    lines = pp.drill("kati", found["kati"])
    assert lines[0].startswith("2026-01-02") and lines[1].startswith("undated")


def test_months_weekdays_and_function_words_are_no_one():
    assert (
        pp.persons(pile_of(a="March came in like a lion. See you Monday.\n")) == set()
    )
    assert pp.persons(pile_of(a="Then came the rain.\n")) == set()


def test_the_values_code_writes_capitalized_are_no_one():
    """A line of code leaves None, calls True: no one, though code writes
    them capitalized every time and so a roster of a repository led with
    them. A name beside them still counts."""
    code = "self.left None\nok = True\nif x is False:\n    calls True\nKati rang.\n"
    assert pp.persons(pile_of(a=code)) == {"kati"}


def test_every_mention_counts_in_any_case_and_is_dated(tmp_path):
    b = box(tmp_path, {
        "log.md": "2026-01-02 Kati came by.\nthanks kati!\n",
        "mail/2026-02-01.txt": "KATI'S invoice attached\n",
    })  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(b))
    lines = got.stdout.splitlines()
    assert got.returncode == 0
    assert lines[0] == "    3  Kati  in 2 files, 2026-01-02 to 2026-02-01"
    assert lines[1] == "1 people, by what the files do with a name"
    got = run(str(HERE / "people.py"), "--box", str(b), "KATI")
    lines = got.stdout.splitlines()
    assert lines[0].startswith("2026-01-02") and "log.md:1" in lines[0]
    assert lines[1].startswith("2026-01-02") and "log.md:2" in lines[1]
    assert lines[2].startswith("2026-02-01") and "mail/2026-02-01.txt:1" in lines[2]
    assert lines[3] == '3 mentions of "Kati" in 2 files'
    assert got.stdout == run(str(HERE / "people.py"), "--box", str(b), "kati").stdout


def test_the_roster_comes_most_mentioned_first_and_spans_skip_the_undated():
    pile = pile_of(**{
        "a.md": "Kati came.\nKati again, kati twice in a line counts once.\nkati.\n",
        "b.md": "2026-01-02 met Priya\n",
    })  # fmt: skip
    found = pp.mentions(pile, pp.persons(pile))
    lines = pp.roster(found)
    assert lines[0].startswith("    3  Kati ") and "to" not in lines[0], (
        "a mention is a line; no dated mention, no span"
    )
    assert (
        lines[1].startswith("    1  Priya") and "2026-01-02 to 2026-01-02" in lines[1]
    )


def test_nobody_found_and_nobody_by_that_name_escalate(tmp_path):
    b = box(tmp_path, {"garden.md": "Tomatoes want sun.\n"})
    got = run(str(HERE / "people.py"), "--box", str(b))
    assert got.returncode == 42 and "No word of your folder" in got.stdout
    b2 = box(tmp_path / "b2", {"a.md": "Kati came by.\n"})
    got = run(str(HERE / "people.py"), "--box", str(b2), "gerry")
    assert got.returncode == 42 and 'answers to "gerry"' in got.stdout


def test_a_bad_command_line_and_a_folder_that_is_no_box_are_refused(tmp_path):
    got = run(str(HERE / "people.py"))
    assert got.returncode == 2 and "people.py" in got.stderr
    got = run(str(HERE / "people.py"), "--box", str(tmp_path / "b"), "a", "b")
    assert got.returncode == 2, "one person at a time"
    got = run(str(HERE / "people.py"), "--box", str(tmp_path))
    assert got.returncode == 2 and "not a kernel box" in got.stderr
    got = run(str(HERE / "people.py"), "--box", str(tmp_path / "b"), "--long")
    assert got.returncode == 2, "an option it doesn't know is no one's name"


def test_json_gives_the_roster_and_every_drill_down_in_one_report(tmp_path):
    import json

    b = box(tmp_path, {
        "log.md": "2026-01-02 Kati came by.\nthanks kati!\nmet Priya at the market\n",
        "mail/2026-02-01.txt": "KATI'S invoice attached\n",
    })  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(b), "--json")
    assert got.returncode == 0
    doc = json.loads(got.stdout)
    assert (doc["addon"], doc["state"]) == ("people", "populated")
    assert doc["said"] == "2 people, by what the files do with a name"
    assert [g["name"] for g in doc["groups"]] == ["Kati", "Priya"], (
        "most mentioned first"
    )
    kati = doc["groups"][0]["rows"]
    assert [r["where"] for r in kati] == [
        "log.md:1",
        "log.md:2",
        "mail/2026-02-01.txt:1",
    ]
    assert kati[0]["what"] == "2026-01-02  2026-01-02 Kati came by."
    assert kati[2]["what"] == "2026-02-01  KATI'S invoice attached"
    # the same places and lines the drill-down prints, a person at a time
    drill = run(str(HERE / "people.py"), "--box", str(b), "kati").stdout.splitlines()
    assert len(drill) == len(kati) + 1
    for line, row in zip(drill, kati):
        assert row["where"] in line and row["what"].split("  ", 1)[1] in line
    assert run(str(HERE / "people.py"), "--json", "--box", str(b)).stdout == got.stdout


def test_json_named_gives_that_person_alone_and_undated_mentions_last(tmp_path):
    import json

    b = box(tmp_path, {"z.md": "Kati came by.\nmet Priya\n", "a.md": "2026-01-02 met Kati\n"})  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(b), "KATI", "--json")
    doc = json.loads(got.stdout)
    assert got.returncode == 0 and [g["name"] for g in doc["groups"]] == ["Kati"]
    assert doc["said"] == "1 people, by what the files do with a name"
    whats = [r["what"] for r in doc["groups"][0]["rows"]]
    assert whats[0].startswith("2026-01-02  ") and whats[1].startswith("undated  ")


def test_json_puts_people_mentioned_as_often_in_order_of_name():
    """The roster's own order, so the two never disagree: most mentioned
    first, and by name among those mentioned as often."""
    pile = pile_of(a="Priya came by.\nKati came by.\nMags came by.\nmet Mags again\n")
    found = pp.mentions(pile, pp.persons(pile))
    assert [g["name"] for g in pp.report(found)["groups"]] == ["Mags", "Kati", "Priya"]
    assert [ln.split()[1] for ln in pp.roster(found)[:3]] == ["Mags", "Kati", "Priya"]


def test_json_cuts_a_long_line_at_a_hundred_as_the_drill_down_does(tmp_path):
    import json

    b = box(tmp_path, {"a.md": "Kati came by " + "y" * 200 + "\n"})
    doc = json.loads(run(str(HERE / "people.py"), "--box", str(b), "--json").stdout)
    (row,) = doc["groups"][0]["rows"]
    assert row["what"] == "undated  " + ("Kati came by " + "y" * 200)[:100]


def test_json_says_empty_when_no_one_is_named_and_still_escalates(tmp_path):
    import json

    b = box(tmp_path, {"garden.md": "Tomatoes want sun.\n"})
    got = run(str(HERE / "people.py"), "--box", str(b), "--json")
    assert got.returncode == 42
    assert json.loads(got.stdout) == {
        "addon": "people", "state": "empty", "groups": [],
        "said": "No word of your folder does what the files do with a name.",
    }  # fmt: skip
    b2 = box(tmp_path / "b2", {"a.md": "Kati came by.\n"})
    got = run(str(HERE / "people.py"), "--box", str(b2), "gerry", "--json")
    doc = json.loads(got.stdout)
    assert got.returncode == 42 and doc["state"] == "empty" and "gerry" in doc["said"]


def test_called_naming_a_thing_is_no_one_called():
    pile = pile_of(a="A scooter rally called Scotch Turkey Fest.\nScotch again.\n")
    assert pp.persons(pile) == set(), "a rally called Scotch names the rally"
    for text in ("The town is called Moab.\n", "it was called Gotham\n",
                 "an old club also called Vespa\n", "the big one called Amerivespa\n"):  # fmt: skip
        assert pp.persons(pile_of(a=text)) == set(), text
    # a person who calls, or is called, still does a person's thing
    assert pp.persons(pile_of(a="Dad called Nell about the piano.\n")) == {
        "dad",
        "nell",
    }
    assert pp.persons(pile_of(a="I called Priya twice.\n")) == {"priya"}
    assert pp.persons(pile_of(a="Then called Ferris.\n")) == {"ferris"}
    # one naming match doesn't hide a call later in the line
    got = pp.persons(pile_of(a="a band called Wire; then I called Ada.\n"))
    assert got == {"ada"}


def test_a_line_of_code_is_no_ones_doing_but_its_mentions_count():
    code = "# Willow fleet API -- calls Willow server\nKeep replies short.\n"
    for name in ("a.py", "b.ts", "c.astro", "d.SQL", "e.sh"):
        assert pp.persons(pile_of(**{name: code})) == set(), name
    pile = pile_of(
        **{"notes.md": "Willow called back.\n", "api.py": "# calls Willow\n"}
    )
    assert pp.persons(pile) == {"willow"}, "a note's doing counts, code's doesn't"
    found = pp.mentions(pile, pp.persons(pile))
    assert len(found["willow"]) == 2, "the code's line still mentions her"
    assert pp.persons(pile_of(**{"page.html": "Nell said hi.\n"})) == {"nell"}, (
        "a page is not code"
    )


def test_a_credited_name_is_a_person_and_may_be_several_words():
    line = "Hosted by Ogden, Utah, organized by Fat Bastard and Just the Tiph.\n"
    assert pp.persons(pile_of(a=line)) == {"fat bastard", "just the tiph"}
    for text, who in [
        ("Annual rally organized by Sweetpea.\n", {"sweetpea"}),
        ("TBD, proposed by Dudley to be hosted in Paliza.\n", {"dudley"}),
        ("Founded by Joe, Paul, and Dave in 1993.\n", {"joe", "paul", "dave"}),
        ("Run by Ana & Jo.\n", {"ana", "jo"}),
        ("led by Mags; started by Gerry\n", {"mags", "gerry"}),
        ("organised by Teo van Dijk\n", {"teo van dijk"}),
    ]:
        assert pp.persons(pile_of(a=text)) == who, text
    # hosted is a town's or a club's as often; a lowercase run credits no one
    for text in ("Hosted by Phoenix, Arizona.\n", "organized by the club\n",
                 "run by hand\n", "Organized by\n"):  # fmt: skip
        assert pp.persons(pile_of(a=text)) == set(), text


def test_a_credited_name_written_lowercase_more_often_is_no_one():
    pile = pile_of(
        a="organized by Fat Bastard\n", b="a fat bastard of a hill\nfat bastard\n"
    )
    assert pp.persons(pile) == set()
    assert pp.written_as_name(
        pile_of(a="Just the Tiph\njust the tiph\n"), "just the tiph"
    )
    assert not pp.written_as_name(pile_of(a="no one here\n"), "just the tiph")


def test_a_name_credited_and_written_before_a_year_is_a_club_or_an_event():
    pile = pile_of(
        a="Co-organized by Pharaohs and Secret Society for many years.\n",
        b="Secret Society - 2003\nPharaohs 30th Anniversary\n",
    )
    assert pp.persons(pile) == set()
    for title in (
        "Dudley 2003",
        "Dudley: 1999",
        "Dudley 10 Year rally",
        "Dudley 15 years on",
    ):
        got = pp.persons(pile_of(a="proposed by Dudley\n", b=title + "\n"))
        assert got == set(), title
    # a date after the name isn't a year after a title, and a person who
    # does a person's thing stands though the files write a year after them
    assert pp.persons(
        pile_of(a="proposed by Dudley\n", b="Dudley 2003-05-01 rang\n")
    ) == {"dudley"}
    pile = pile_of(a="organized by Kati\n", b="Kati said hi.\nKati 2024 was good.\n")
    assert pp.persons(pile) == {"kati"}


def test_a_name_of_several_words_is_mentioned_shown_and_asked_whole(tmp_path):
    b = box(tmp_path, {
        "a.md": "2023-06-01 Organized by Fat Bastard and Just the Tiph.\n",
        "b.md": "Thanks to just  the tiph for the patches.\nJust a tip.\n",
    })  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(b))
    assert got.returncode == 0
    assert "Just the Tiph  in 2 files, 2023-06-01 to 2023-06-01" in got.stdout
    assert "Fat Bastard" in got.stdout
    got = run(str(HERE / "people.py"), "--box", str(b), "Just  the TIPH")
    assert got.returncode == 0, got.stderr
    assert got.stdout.endswith('2 mentions of "Just the Tiph" in 2 files\n')
    assert pp.shown("teo van dijk") == "Teo van Dijk" and pp.shown("nell") == "Nell"


def proposed(b: Path, path: str, data: str) -> str:
    """A record proposed through the kernel, as consent-register writes one:
    its own question first, then the proposal, waiting on the seal."""
    import json
    import re

    assert run(str(KERNEL), "bite", "--box", str(b), path, *NOW).returncode in (0, 42)
    prop = {"path": path, "data": data, "cites": [], "claim": path}
    sugg = b.parent / "suggestion.jsonl"
    sugg.write_text(json.dumps(prop) + "\n")
    got = run(str(KERNEL), "propose", "--box", str(b), "--file", str(sugg), *NOW)
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout + got.stderr)[0]


def test_a_death_the_keeper_sealed_is_marked_and_cited_first(tmp_path):
    import json

    b = box(
        tmp_path, {"rallies.md": "2004-05-01 Ada rode to Moab.\nKati met Ada there.\n"}
    )
    death = proposed(b, "consent/ada/died.md",
                     "Person: ada\nDied: 2026-10-01\nSaid by: her daughter\n")  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(b))
    assert "died" not in got.stdout, "a death waiting on the seal counts for nothing"
    assert run(str(KERNEL), "seal", "--box", str(b), death).returncode == 0

    got = run(str(HERE / "people.py"), "--box", str(b))
    ada = next(line for line in got.stdout.splitlines() if "Ada" in line)
    assert ada.endswith(", died 2026-10-01")
    kati = next(line for line in got.stdout.splitlines() if "Kati" in line)
    assert "died" not in kati

    got = run(str(HERE / "people.py"), "--box", str(b), "ada")
    first = got.stdout.splitlines()[0]
    assert first.startswith("2026-10-01") and "consent/ada/died.md" in first
    assert first.endswith("died, as her daughter said")
    assert got.stdout.splitlines()[-1] == '2 mentions of "Ada" in 1 file'

    doc = json.loads(run(str(HERE / "people.py"), "--box", str(b), "--json").stdout)
    rows = next(g["rows"] for g in doc["groups"] if g["name"] == "Ada")
    assert rows[0] == {"where": "consent/ada/died.md",
                       "what": "2026-10-01  died, as her daughter said"}  # fmt: skip
    assert len(rows) == 3
    assert set(pp.deaths(b)) == {"ada"}
    with (b / "record.jsonl").open("a") as f:
        f.write("not a row\n")
    assert pp.deaths(b) == {}, "a record that doesn't verify gives no one dead"


def test_a_name_two_share_is_split_as_the_keepers_sealed_listings_say(tmp_path):
    """The toy store's two Marisols, and a row only for a name mentioned."""
    b = box(tmp_path, {"register.md": "Marisol rang up the sale.\nMarisol paid.\n",
                       "minutes.md": "Marisol said the bonds matured.\n"
                                     "Bernie says Gerry's Men's Shed could make one.\n"})  # fmt: skip
    marks = [proposed(b, f"consent/{n}/known.md",
                      f"Person: Marisol {n}\nAlso: Marisol\nIn: {where}\nSaid by: the keeper\n")
             for n, where in (("Vega", "the whole box"), ("Archuleta", "minutes.md"))]  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(b))
    assert "3  Marisol " in got.stdout, "listings waiting on the seal split nothing"
    assert "Gerry " in got.stdout and "Gerry's" not in got.stdout
    for m in marks:
        assert run(str(KERNEL), "seal", "--box", str(b), m).returncode == 0
    got = run(str(HERE / "people.py"), "--box", str(b)).stdout
    assert "2  Marisol Vega " in got and "1  Marisol Archuleta " in got, got
    assert "  Marisol  " not in got


def test_only_a_sealed_death_counts_not_another_answer(tmp_path):
    b = box(tmp_path, {"rallies.md": "Ada rode to Moab.\n"})
    grant = proposed(b, "consent/ada/2026-10-23-keep.md",
                     "Narrator: Ada\nFiles: rallies.md\nMay: keep\nHeld by: the club\n"
                     "Given: 2026-10-23\nUntil: no end\n")  # fmt: skip
    assert run(str(KERNEL), "seal", "--box", str(b), grant).returncode == 0
    assert pp.deaths(b) == {}


def test_a_name_and_its_quoted_nickname_are_each_a_person():
    pile = pile_of(a='Rowan "Bird" Hart brought the flags.\nInes ("Sparky") too.\n')
    assert pp.persons(pile) == {"rowan", "bird", "ines", "sparky"}
    # of several words, kept whole; written lowercase more often, no one
    got = pp.persons(pile_of(a='Odette "Big Wheel" Marsh led the ride out.\n'))
    assert got == {"odette", "big wheel"}
    # a quoted word not capitalized is speech; a name before a year a title
    assert pp.persons(pile_of(a='Kati "okay" then.\n')) == set()
    # a title a paper quotes after a name, with no surname after it, is none
    for text in ('Capitol "Mohawk"; 11:50\n', 'Singing Society "Sloboda" outline\n',
                 'South Omaha "Sun" of May 12\n'):  # fmt: skip
        assert pp.persons(pile_of(a=text)) == set(), text
    assert pp.persons(pile_of(a="We met Wed at noon.\n")) == set()
    pile = pile_of(a='Camp "Scoot" again.\n', b="Camp 2019\nScoot 10th\n")
    assert pp.persons(pile) == set()
    # the nickname doing a person's thing stands, whatever follows it
    pile = pile_of(a='Camp "Scoot" again.\nScoot rang.\n', b="Camp 2019\nScoot 2019\n")
    assert pp.persons(pile) == {"scoot"}


#: a shoebox: what each person's files write as theirs, and what they don't
SHOEBOX = (
    "Grandma said the quilt was her mother's.\n"
    "Grandma's quilt is in the attic now, next to Dad’s 1964 Vespa GS.\n"
    "Dad rode his Lambretta to Gambier in 1971.\n"
    "Deb said she'd bring her PX200 and her old blue jacket.\n"
    "Deb's husband called about the rally. Deb's going anyway.\n"
    "The trophy that belonged to Al sits on the mantel.\n"
    "Al said the patch was the best one. Al's riding jacket (the green one).\n"
    "Deb and Al swapped his tools for her tent.\n"
    "Dad called Al. Dad's got the keys. Dad's put it in the shed.\n"
)


def test_a_persons_things_are_what_the_files_write_as_theirs(tmp_path):
    b = box(tmp_path, {"shoebox.txt": SHOEBOX})
    got = run(str(HERE / "people.py"), "--box", str(b), "--things")
    assert got.returncode == 0, got.stderr
    assert got.stdout == (
        "  Al       trophy, riding jacket\n"
        "  Dad      1964 Vespa GS, Lambretta\n"
        "  Deb      PX200, old blue jacket\n"
        "  Grandma  quilt\n"
        "4 people with things your files write as theirs\n"
    )
    deb = run(str(HERE / "people.py"), "--box", str(b), "deb", "--things")
    assert deb.stdout == (
        "    1  old blue jacket  shoebox.txt:4\n"
        "    1  PX200            shoebox.txt:4\n"
        "2 things your files write as Deb's\n"
    )
    assert (
        run(str(HERE / "people.py"), "--box", str(b), "nobody", "--things").returncode
        == 42
    )
    js = run(
        str(HERE / "people.py"), "--box", str(b), "al", "--things", "--json"
    ).stdout
    assert '"name": "Al"' in js and "shoebox.txt:6" in js


def test_no_thing_is_a_person_a_verb_or_a_word_alone():
    names = {"helen"}
    for said in ("husband called", "mother's.", "going anyway", "got the keys",
                 "put it in", "expires 2029", "favourite.", "19 now", "Helen",
                 "the best", "engaged"):  # fmt: skip
        assert pp.thing(said, names) is None, said
    assert pp.thing("own computer since 2021 He") == "own computer"
    assert pp.thing("graduation (slow, personal)") == "graduation"
    assert pp.thing("bag, page 40") == "bag"
    assert pp.thing("wedding ring, and") == "wedding ring"


def test_no_thing_is_a_body_a_role_a_sum_or_an_abstraction():
    """As a trial's record writes them: "his left hand", "her master", "his
    evidence", "40 s.", never a thing someone owns."""
    for said in ("left hand", "arm and", "prisoner", "master", "men",
                 "evidence", "possession", "5 s. 6 d.", "2 l."):  # fmt: skip
        assert pp.thing(said) is None, said
    assert pp.thing("Mr Smith", {"smith"}) is None, "a title is no thing"
    assert pp.thing("watch, value 40 s.") == "watch"
    assert pp.thing("silver watch towards") == "silver watch"


def test_a_place_left_a_kind_of_someone_or_so_called_is_no_one():
    """As the WPA's life histories write them."""
    for text in ("Train 54 left Portland.\nWe visited Quebec.\n",
                 "an old Indian came in and ate the beans.\n",
                 'the so-called American hotel\n'):  # fmt: skip
        assert pp.persons(pile_of(a=text)) == set(), text
    assert pp.persons(pile_of(a="Ferris left early.\n")) == {"ferris"}
    assert pp.persons(pile_of(a="a man named Carew called.\n")) == {"carew"}
    assert pp.persons(pile_of(a="before he came West and forgot\n")) == set()
    assert pp.persons(pile_of(a="There comes Johnnie with a case\n")) == {"johnnie"}


def test_a_papers_rank_body_and_home_town_are_no_one():
    """As Chronicling America's pages write them."""
    for text in ("says Col. Culp, and told Capt. Loch\n",
                 "The Rambler's Club met at noon. The Army said so.\n",
                 "Mrs. Heintz, of Covington visited here.\n",
                 "Mr. Walker of Ocean Springs visited.\n"):  # fmt: skip
        assert pp.persons(pile_of(a=text)) == set(), text
    assert pp.persons(pile_of(a="the son of Tom visited.\n")) == {"tom"}
    # a street after its name, and a mail's sender by their whole name
    assert pp.persons(pile_of(a="Everyone on Harbor Street helped bail.\n")) == set()
    assert pp.persons(pile_of(a="Penny Lane said no.\n")) == {"lane"}
    got = pp.persons(pile_of(a="From: Teo Marinescu <teo@example.org>\n"
                               "From: Kellner Electric Supply <orders@example.org>\n"))  # fmt: skip
    assert got == {"teo marinescu"}


def test_a_directorys_entry_is_a_person_by_their_whole_name():
    """As the Flushing directory of 1885 is scanned: surname first, a margin's
    smudge before it, an initial or a middle name, a home after h or bds."""
    text = ("^^ Fairbrother Charles, butcher, GO Main, h lk2 Prince\n"
            "d 2 Graham C Augustus, (clerk N Y), h Hillside ave\n"
            "2 - Graham James Yarnum, h Hillside ave nr Jamaica ave\n"
            "iH-f Field Peter E (letter carrier, X. Y.)( h Lawrence\n"
            "Gourley Ann Mrs, bds 9 Union\n"
            "Grand Army Republic Hall, 71 Broadway\n"
            "GRANT JOHN J, proprietor, h 4 Main\n")  # fmt: skip
    for wide in (False, True):
        assert pp.persons(pile_of(a=text), wide=wide) == {
            "fairbrother charles", "graham c augustus", "graham james yarnum",
            "field peter e", "gourley ann",
        }  # fmt: skip
    # a sentence is no entry, nor is a letter's greeting a name's part
    assert pp.listed("We met Ada Okafor, and her h 12 friends") == []
    assert pp.listed("Dear John Smith, see h 4") == ["john smith"]


def test_wide_keeps_everyone_a_narrower_roster_passes_over_for_consent():
    """Consent reads wide: a word wrongly taken for someone holds a file for
    a grant, but a person missed lets it out without their say."""
    for text, who in (("We visited Grandma.\n", {"grandma"}),
                      ("a friend Maria came by.\n", {"maria"}),
                      ('Ray "Hoss" came by.\n', {"ray", "hoss"}),
                      ("Justice said no.\n", {"justice"}),
                      ("We met Tues at noon.\n", {"tues"}),
                      ("Mrs. Heintz, of Covington visited.\n", {"covington"}),
                      ("The Club met.\n", {"club"}),
                      ("We met Tues. Femia kept one.\n", {"tues", "femia"})):  # fmt: skip
        pile = pile_of(a=text)
        assert pp.persons(pile) == set(), text
        assert pp.persons(pile, wide=True) == who, text
    # a month and a value code writes are still no one, wide or not
    assert pp.persons(pile_of(a="March came in. left None\n"), wide=True) == set()


def test_a_house_number_or_how_long_is_no_events_year():
    for text in ("Address 2071 SW Park Avenue\n", "Address 5471 Ellis Ave., Chicago\n",
                 "Address 2069 SW Park.\n", "Address 2071 SW Park Avenue. Portland.\n",
                 "worked on the Spade Ranch 14 years\n"):  # fmt: skip
        assert pp.events(pile_of(a=text * 2), set()) == set(), text
    assert pp.events(pile_of(a="Amerivespa 2004 in St. Louis\n" * 2), set()) == {
        "amerivespa"
    }
    # one word and a year, written once, is as often a record or a model
    assert pp.events(pile_of(a="Amerivespa 2004 in St. Louis\n"), set()) == set()


def test_no_thing_runs_on_into_an_adverb_or_a_cut_word():
    assert pp.thing("house completely furnished") == "house"
    assert pp.thing("store- keeper") is None, "the line's end cut it"
    assert pp.thing("scooter rally") == "scooter rally"


def test_a_saints_s_is_a_place_not_the_saints(tmp_path):
    files = {"a.txt": "James said hi.\nWe walked in St. James's Park.\n"
                      "James's watch was taken.\n"}  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(box(tmp_path, files)), "--things")
    assert (
        got.stdout
        == "  James  watch\n1 people with things your files write as theirs\n"
    )


def test_no_thing_on_a_line_of_code_or_with_two_people_in_it(tmp_path):
    files = {"a.py": 'root = "Notes/Bernie\'s Vault/"\n',
             "b.txt": "Bernie said hi.\nKati said hi.\nBernie and Kati swapped her tent.\n"}  # fmt: skip
    got = run(str(HERE / "people.py"), "--box", str(box(tmp_path, files)), "--things")
    assert got.returncode == 42
    assert got.stdout == "No thing your files write as anyone's.\n"


WEIGHED = (
    "Mom said the tuner rang.\nPat said hi.\n"
    "Hammers came for Mom's Weiler. Beautiful.\n31 Oct - Mags & Pat's Helen\n"
)


def test_a_name_after_s_is_weighed_until_you_seal_what_it_is(tmp_path):
    b = box(tmp_path, {"diary.txt": WEIGHED})
    people = [str(HERE / "people.py"), "--box", str(b), "--things"]
    got = run(*people)
    assert got.stdout == (
        "  Mom  Weiler (?)\n"
        "  Pat  Helen (?)\n"
        "2 people with things your files write as theirs\n"
        "(?): a name after 's: you weigh it; things-ask can suggest which, for your seal\n"
    )
    pat = run(*people[:3], "pat", "--things").stdout
    assert pat.startswith(
        "    1  Helen  diary.txt:4  (a name after 's: you weigh it)\n"
    )
    js = run(*people, "--json").stdout
    assert "Helen  (a name after 's: you weigh it)  31 Oct" in js
    helen = proposed(b, "things/helen.txt", "Word: Helen\nIs: person\n")
    assert run(*people).stdout == got.stdout, "waiting on the seal, nothing counts"
    assert run(str(KERNEL), "seal", "--box", str(b), helen).returncode == 0
    weiler = proposed(b, "things/weiler.txt", "Word: Weiler\nIs: thing\n")
    assert run(str(KERNEL), "seal", "--box", str(b), weiler).returncode == 0
    assert run(*people).stdout == (
        "  Mom  Weiler\n1 people with things your files write as theirs\n"
    )


#: a club's rallies and a family's gatherings, and what each holds
GATHERINGS = {
    "rallies.txt": "Back in 2004 we all rode to Amerivespa 2004 in San Diego.\n"
    "Deb won the Concours d'Elegance at Amerivespa 2004, best in show.\n"
    "The Amerivespa 2004 patch is still on my jacket.\n"
    "Everyone at the Duluth Blister Run got soaked.\n"
    "Amerivespa's raffle was a Vespa GTS.\n"
    "The Pharaohs 30th Anniversary had a cake. Rally 2004, Rally 2005.\n"
    "Spring 1987 newsletter, Aug 2004 issue. The Big Wet One Rally scooter rally.\n",
    "family.txt": "Grandma said the quilt was made for the Harter Family Reunion.\n"
    "At the Harter Family Reunion, the pie contest went to Aunt May.\n"
    "Deb said hi.\n",
}


def test_an_event_is_a_name_before_a_year_or_ending_in_an_events_word(tmp_path):
    got = run(
        str(HERE / "people.py"), "--box", str(box(tmp_path, GATHERINGS)), "--events"
    )
    assert got.returncode == 0, got.stderr
    named = [
        ln.split("  in ")[0].strip(" 0123456789") for ln in got.stdout.splitlines()[:-1]
    ]
    assert named == ["Amerivespa", "Harter Family Reunion", "Big Wet One Rally",
                     "Duluth Blister Run", "Pharaohs 30th Anniversary"]  # fmt: skip
    assert got.stdout.endswith("5 events, by what the files do with a name\n")


def test_an_events_things_are_what_it_holds_not_what_it_is(tmp_path):
    b = box(tmp_path, GATHERINGS)
    got = run(str(HERE / "people.py"), "--box", str(b), "--events", "--things")
    assert got.stdout == (
        "  Amerivespa             Concours d'Elegance, patch, raffle\n"
        "  Harter Family Reunion  quilt, pie contest\n"
        "2 events with things your files write as theirs\n"
    )
    one = run(str(HERE / "people.py"), "--box", str(b), "--events", "amerivespa")
    assert one.stdout.endswith('4 mentions of "Amerivespa" in 1 file\n')
    none = run(str(HERE / "people.py"), "--box", str(b), "--events", "deb")
    assert none.returncode == 42
    empty = box(tmp_path / "e", {"a.txt": "Nothing happened.\n"})
    assert (
        run(str(HERE / "people.py"), "--box", str(empty), "--events").returncode == 42
    )
