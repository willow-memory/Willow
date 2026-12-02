"""score-sheet: a card read as it is written, sealed before it is played on,
a game held to it, and check finding a forged row. Cards are made up here."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
RULES = HERE.parent / "rules" / "rules.py"
SCRIPT = HERE / "score_sheet.py"
spec = importlib.util.spec_from_file_location("score_sheet", SCRIPT)
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)
kernel = ss.kernel
NOW = ["--now", "2026-12-01T09:00:00Z"]
CARDS = """# Cards

## Toy

A made-up card, for the tests.

- ones: 0 to 5
- sixes: 0 to 30 by 6
- Full House: 0 or 25
- extra: 100 (any number of times)
- top bonus: 35 when ones and sixes make 20

## Broken

- ones: lots
"""
TOY = {
    "boxes": [
        {"name": "ones", "takes": [0, 1, 2, 3, 4, 5], "often": False},
        {"name": "sixes", "takes": [0, 6, 12, 18, 24, 30], "often": False},
        {"name": "full-house", "takes": [0, 25], "often": False},
        {"name": "extra", "takes": [100], "often": True},
    ],
    "bonuses": [
        {"name": "top-bonus", "points": 35, "of": ["ones", "sixes"], "mark": 20}
    ],
}


def run(*argv, script: Path = SCRIPT):
    return subprocess.run(
        [sys.executable, str(script), *argv],
        capture_output=True,
        text=True,
        check=False,
    )


class Table:
    def __init__(self, tmp: Path, text: str = CARDS):
        self.pile = tmp / "pile"
        (self.pile / "games").mkdir(parents=True)
        (self.pile / "games" / "cards.md").write_text(text)
        self.box = tmp / "box"
        got = run(
            "init",
            "--box",
            str(self.box),
            "--pile",
            str(self.pile),
            "--key",
            str(tmp / "key"),
            *NOW,
            script=KERNEL,
        )
        assert got.returncode == 0, got.stderr

    def run(self, *argv):
        return run("--box", str(self.box), *argv, *NOW)

    def rows(self):
        return kernel.read(self.box / "record.jsonl")[0]

    def propose(self):
        return run(
            "propose", "--box", str(self.box), *NOW, "games/cards.md", script=RULES
        )

    def seal(self):
        """The person's act, with their key: here the test's own, made for this box."""
        self.propose()
        for r in self.rows():
            if r.get("verdict") == "pass" and r["kind"] == "proposal":
                run("seal", "--box", str(self.box), r["subject"], *NOW, script=KERNEL)

    def forge(self, kind, **fields):
        kernel.append(self.box, NOW[1], kind, who=ss.WHO, **fields)

    def game_n(self):
        return [r for r in self.rows() if r["kind"] == ss.OPEN][-1]["n"]


@pytest.fixture
def t(tmp_path):
    return Table(tmp_path)


@pytest.fixture
def sealed(t):
    t.seal()
    return t


# ── the card ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "spec,want",
    [
        ("0 to 5", [0, 1, 2, 3, 4, 5]),
        ("0 to 30 by 6", [0, 6, 12, 18, 24, 30]),
        ("0 or 25", [0, 25]),
        ("0, 30 or 40", [0, 30, 40]),
        ("0, or 5 to 8", [0, 5, 6, 7, 8]),
        ("50", [50]),
        ("5 TO 7", [5, 6, 7]),
        ("3 to 3", [3]),
        ("7, 3, 3", [3, 7]),
        ("0 to 10 by 4", [0, 4, 8]),
    ],
)
def test_a_boxs_scores_are_read_as_its_card_writes_them(spec, want):
    assert ss.takes(spec) == want


@pytest.mark.parametrize(
    "spec,why",
    [
        (
            "lots",
            "lots: a score is a number, or a run of them like 5 to 30 or 0 to 30 by 6",
        ),
        ("", "a score is a number"),
        ("5 to 3", "5 to 3: a run goes up, by 1 or more"),
        ("0 to 30 by 0", "a run goes up, by 1 or more"),
        ("-5", "-5: a score is a number"),
        ("0 to 99999999", "and not past 10000000"),
        ("99999999", "a score is a number"),
        ("0 to 9000000", "a run is 10,000 scores at most"),
        ("1.5", "a score is a number"),
        ("0 to", "a score is a number"),
    ],
)
def test_what_isnt_a_score_is_said(spec, why):
    with pytest.raises(ValueError, match=why):
        ss.takes(spec)


def test_a_run_of_exactly_10000_steps_is_the_longest():
    assert len(ss.takes("0 to 10000")) == 10001
    with pytest.raises(ValueError, match="a run is 10,000 scores at most"):
        ss.takes("0 to 10001")
    assert ss.takes("10000000") == [10000000]


def test_a_card_is_its_boxes_and_its_bonuses_in_the_order_written():
    section = CARDS.split("## Toy\n")[1].split("## Broken")[0]
    assert ss.read_card(section) == TOY


def test_a_boxs_name_is_its_words_with_dashes_however_it_is_typed():
    assert (
        ss.named("Full House")
        == ss.named("full-house")
        == ss.named("  FULL  house ")
        == "full-house"
    )


@pytest.mark.parametrize(
    "text,why",
    [
        ("- ones: lots", "ones: lots: a score is a number"),
        (
            "- ones: 0 to 5\n- Ones: 0 to 3",
            "Ones: a box has a name, and no two the same",
        ),
        ("- !!!: 0 to 5", "!!!: a box has a name"),
        (
            "- extra: 100 (any number of times)",
            "a card has a box written once, so a game on it ends",
        ),
        ("just words, no boxes", "a card has a box written once"),
        (
            "- ones: 0 to 5\n- bonus: 35 when ones and sevens make 20",
            "bonus counts sevens, and the card has no such box",
        ),
    ],
)
def test_a_card_that_isnt_one_is_said_by_its_line(text, why):
    with pytest.raises(ValueError, match=why):
        ss.read_card(text)


def test_a_bonus_names_its_boxes_with_commas_and_and():
    card = ss.read_card(
        "- a: 0 to 9\n- b: 0 to 9\n- c: 0 to 9\n- all three: 10 when a, b and c make 20\n- two: 5 when a, b makes 3"
    )
    assert card["bonuses"] == [
        {"name": "all-three", "points": 10, "of": ["a", "b", "c"], "mark": 20},
        {"name": "two", "points": 5, "of": ["a", "b"], "mark": 3},
    ]


def test_lines_that_arent_boxes_are_the_tables_own_words():
    card = ss.read_card(
        "Some words: with a colon.\n\n* ones: 0 to 5\n+ twos: 0 to 10 by 2\nmore words"
    )
    assert [b["name"] for b in card["boxes"]] == ["ones", "twos"]


@pytest.mark.parametrize(
    "card",
    [
        None,
        [],
        {"boxes": []},
        {**TOY, "more": 1},
        {"boxes": "x", "bonuses": []},
        {"boxes": [{"name": "ones", "takes": [], "often": False}], "bonuses": []},
        {"boxes": [{"name": "ones", "takes": [1], "often": "no"}], "bonuses": []},
        {"boxes": [{"name": "Ones", "takes": [1], "often": False}], "bonuses": []},
        {"boxes": [{"name": "", "takes": [1], "often": False}], "bonuses": []},
        {"boxes": [{"name": "ones", "takes": [-1], "often": False}], "bonuses": []},
        {"boxes": [{"name": "ones", "takes": ["1"], "often": False}], "bonuses": []},
        {
            "boxes": [{"name": "ones", "takes": [1], "often": False, "x": 1}],
            "bonuses": [],
        },
        {
            "boxes": TOY["boxes"],
            "bonuses": [{"name": "b", "points": "35", "of": ["ones"], "mark": 1}],
        },
        {
            "boxes": TOY["boxes"],
            "bonuses": [{"name": "b", "points": 35, "of": [], "mark": 1}],
        },
        {"boxes": TOY["boxes"], "bonuses": "x"},
    ],
)
def test_a_card_kept_in_a_row_is_held_to_its_shape(card):
    with pytest.raises(ValueError, match="its card isn't one"):
        ss.held(card)


def test_a_card_kept_in_a_row_names_no_box_twice():
    twice = {"boxes": [TOY["boxes"][0], TOY["boxes"][0]], "bonuses": []}
    with pytest.raises(ValueError, match="its card names a box twice"):
        ss.held(twice)
    clash = {
        "boxes": TOY["boxes"],
        "bonuses": [{"name": "ones", "points": 1, "of": ["sixes"], "mark": 1}],
    }
    with pytest.raises(ValueError, match="its card names a box twice"):
        ss.held(clash)
    assert ss.held(TOY) is TOY


@pytest.mark.parametrize(
    "scores,want",
    [
        ([0, 1, 2, 3, 4, 5], "0 to 5"),
        ([0, 6, 12, 18], "0 to 18 by 6"),
        ([0, 25], "0, 25"),
        ([0, 7, 8, 9], "0, 7 to 9"),
        ([50], "50"),
        ([0, 30, 40], "0, 30, 40"),
        ([1, 2], "1, 2"),
    ],
)
def test_scores_are_said_the_way_a_card_writes_them(scores, want):
    assert ss.spoken(scores) == want


@pytest.mark.parametrize(
    "scores,want",
    [
        ([1, 2, 3], "1 to 3"),
        ([0, 5, 10], "0 to 10 by 5"),
        ([1, 3], "1, 3"),
        ([0, 1, 2, 5, 6, 7], "0 to 2, 5 to 7"),
        ([0, 2, 4, 5], "0 to 4 by 2, 5"),
        ([0, 1, 3, 5, 7], "0, 1 to 7 by 2"),
        ([4], "4"),
        ([], ""),
    ],
)
def test_a_run_is_three_or_more_evenly_apart_and_what_is_left_is_said_singly(
    scores, want
):
    assert ss.spoken(scores) == want
    assert ss.takes(want) == scores if want else True


def test_an_empty_score_between_commas_is_said_with_the_whole_of_what_was_written():
    with pytest.raises(ValueError, match="^0,,5: a score is a number"):
        ss.takes("0,,5")
    with pytest.raises(ValueError, match="^lots: a score is a number"):
        ss.takes("0, lots")


# ── sealed before it is played on ────────────────────────────────────────────
def test_a_card_nobody_proposed_waits_and_says_how(t):
    for argv in (("card", "Toy"), ("new", "Toy")):
        got = t.run(*argv)
        assert got.returncode == 42 and got.stderr == ""
        assert (
            got.stdout
            == "waiting: no rule named Toy is proposed: write the card in your folder, then rules.py propose FILE\n"
        )
    assert not any(r["kind"] == ss.OPEN for r in t.rows())


def test_a_card_proposed_waits_on_the_seal_and_names_it(t):
    t.propose()
    subject = next(r["subject"] for r in t.rows() if r["kind"] == "proposal")
    got = t.run("new", "Toy")
    assert got.returncode == 42
    assert (
        got.stdout
        == f"waiting: the card Toy waits on your seal: python kernel.py seal --box {t.box} {subject}\n"
    )
    assert not any(r["kind"] in (ss.OPEN, "seal") for r in t.rows()), "code never seals"


def test_a_sealed_card_is_read_back_as_the_sheet_understands_it(sealed):
    got = sealed.run("card", "toy")
    assert got.returncode == 0
    assert got.stdout == (
        "ones        0 to 5\n"
        "sixes       0 to 30 by 6\n"
        "full-house  0, 25\n"
        "extra       100   (any number of times)\n"
        "top-bonus   35 when ones, sixes make 20\n"
    )


def test_a_sealed_card_the_sheet_cant_read_is_refused_by_its_line(sealed):
    for argv in (("card", "Broken"), ("new", "Broken")):
        got = sealed.run(*argv)
        assert (
            got.returncode == 2
            and got.stderr
            == "refused: the card Broken as sealed: ones: lots: a score is a number, or a run of them like 5 to 30 or 0 to 30 by 6\n"
        )


# ── a game ───────────────────────────────────────────────────────────────────
def test_a_turn_writes_one_box_and_passes_the_turn():
    g = ss.Game(TOY, 2)
    assert g.write("sixes", 18) == {
        "seat": "north",
        "round": 1,
        "into": "sixes",
        "score": 18,
        "made": [],
        "total": 18,
    }
    assert (g.turn, g.round) == (1, 1)
    assert g.write("ones", 3)["seat"] == "east" and (g.turn, g.round) == (0, 2)


@pytest.mark.parametrize("box,score,why", [("sixes", 7, "7 isn't a score sixes takes: 0 to 30 by 6"), ("full-house", 28, "28 isn't a score full-house takes: 0, 25"), ("sixes", "6", "6 isn't a score sixes takes"), ("sixes", True, "True isn't a score sixes takes"), ("chance", 5, "chance isn't a box on the card: ones, sixes, full-house, extra"), (None, 5, "None isn't a box on the card"), ("top-bonus", 35, "top-bonus isn't a box on the card")])  # fmt: skip
def test_what_the_card_doesnt_take_isnt_written(box, score, why):
    g = ss.Game(TOY, 1)
    with pytest.raises(ValueError, match=why):
        g.write(box, score)
    assert g.sheets == [{}] and g.round == 1


def test_a_box_is_written_once_unless_its_card_says_otherwise():
    g = ss.Game(TOY, 1)
    g.write("sixes", 6)
    with pytest.raises(ValueError, match="north's sixes is already written in"):
        g.write("sixes", 12)
    g.write("extra", 100)
    assert g.write("extra", 100)["total"] == 206 and g.sheets[0]["extra"] == [100, 100]


def test_a_bonus_is_added_when_its_boxes_make_its_mark_and_said_once():
    g = ss.Game(TOY, 1)
    assert g.write("sixes", 18)["made"] == [] and g.total(0) == 18
    said = g.write("ones", 2)
    assert (
        said["made"] == ["top-bonus"]
        and said["total"] == 55
        and g.bonuses(0) == {"top-bonus": 35}
    )
    assert g.write("extra", 100)["made"] == [] and g.total(0) == 155
    short = ss.Game(TOY, 1)
    short.write("sixes", 18)
    assert short.write("ones", 1)["made"] == [] and short.total(0) == 19


def test_a_game_is_over_when_every_write_once_box_is_full_and_the_most_wins():
    g = ss.Game(TOY, 2)
    for box, a, b in [("ones", 5, 0), ("sixes", 30, 6), ("full-house", 25, 0)]:
        assert not g.over
        g.write(box, a)
        g.write(box, b)
    assert g.over and g.result() == "north won, 95 to 6"
    with pytest.raises(ValueError, match="the game is over"):
        g.write("extra", 100)


def test_the_written_often_box_doesnt_hold_a_game_open_or_end_it():
    g = ss.Game(TOY, 1)
    g.write("extra", 100)
    assert not g.over
    for box in ("ones", "sixes", "full-house"):
        g.write(box, 0)
    assert g.over and g.result() == "north finished on 100"


def test_seats_level_tie_and_three_are_told_every_score():
    g = ss.Game(TOY, 3)
    for box, scores in [
        ("ones", (1, 1, 0)),
        ("sixes", (6, 6, 0)),
        ("full-house", (0, 0, 0)),
    ]:
        for s in scores:
            g.write(box, s)
    assert g.result() == "north and east tied on 7"
    g = ss.Game(TOY, 3)
    for box, scores in [
        ("ones", (1, 2, 0)),
        ("sixes", (6, 6, 0)),
        ("full-house", (0, 0, 25)),
    ]:
        for s in scores:
            g.write(box, s)
    assert g.result() == "south won, 25 to 8, 7"


@pytest.mark.parametrize("seats", [0, 9, None, "2", True])
def test_a_game_seats_one_to_eight(seats):
    with pytest.raises(ValueError, match="a game seats 1 to 8"):
        ss.Game(TOY, seats)
    assert ss.Game(TOY).seats == 2 and ss.Game(TOY, 8).seats == 8


# ── on the record ────────────────────────────────────────────────────────────
def test_new_opens_a_game_on_the_sealed_card_and_keeps_the_card_in_its_row(sealed):
    got = sealed.run("new", "Toy", "3")
    op = sealed.rows()[-1]
    assert got.returncode == 0 and (
        op["kind"],
        op["name"],
        op["seats"],
        op["card"],
    ) == (ss.OPEN, "Toy", 3, TOY)
    assert op["rule"].startswith("proposal:") and op["rule"] in [
        r["subject"] for r in sealed.rows() if r["kind"] == "seal"
    ]
    assert (
        got.stdout
        == f"new game of Toy at row {op['n']}, 3 seats\nToy, round 1, north to write: write BOX SCORE\n"
    )


def test_one_seat_is_said_as_one_and_two_is_the_seats_unless_told(sealed):
    assert ", 2 seats\n" in sealed.run("new", "Toy").stdout
    for box in ("ones", "sixes", "full-house"):
        sealed.run("write", box, "0")
        sealed.run("write", box, "0")
    assert ", 1 seat\n" in sealed.run("new", "Toy", "1").stdout


def test_write_keeps_the_turn_as_one_row_and_says_the_bonus_made(sealed):
    sealed.run("new", "Toy", "1")
    n = sealed.game_n()
    got = sealed.run("write", "sixes", "18")
    row = sealed.rows()[-1]
    assert {k: row[k] for k in ("kind", "seat", "round", "into", "score", "made", "total", "result", "game")} == {"kind": ss.WRITE, "seat": "north", "round": 1, "into": "sixes", "score": 18, "made": [], "total": 18, "result": "on", "game": n}  # fmt: skip
    assert (
        got.stdout
        == f"north writes 18 in sixes: 18 in all   (row {row['n']})\nToy, round 2, north to write: write BOX SCORE\n"
    )
    got = sealed.run("write", "Full House", "25")
    assert (
        sealed.rows()[-1]["into"] == "full-house"
        and "north writes 25 in full-house: 43 in all" in got.stdout
    )
    got = sealed.run("write", "ones", "2")
    assert sealed.rows()[-1]["made"] == ["top-bonus"]
    assert got.stdout.splitlines() == [
        f"north writes 2 in ones, and makes top-bonus: 80 in all   (row {row['n'] + 2})",
        "the game is over: north finished on 80",
    ]


def test_show_prints_every_sheet_with_its_bonuses_and_whose_turn(sealed):
    sealed.run("new", "Toy")
    for box, score in [
        ("sixes", "24"),
        ("ones", "3"),
        ("extra", "100"),
        ("extra", "100"),
        ("extra", "100"),
    ]:
        sealed.run("write", box, score)
    assert sealed.run("show").stdout == (
        "            north   east\n"
        "ones            .      3\n"
        "sixes          24      .\n"
        "full-house      .      .\n"
        "extra     100+100    100\n"
        "top-bonus      35      .\n"
        "total         259    103\n"
        "\n"
        "Toy, round 3, east to write: write BOX SCORE\n"
    )


def test_a_whole_game_holds_and_a_new_one_waits_for_it(sealed):
    sealed.run("new", "Toy")
    assert "isn't over" in sealed.run("new", "Toy").stderr
    for box, a, b in [
        ("ones", "5", "0"),
        ("sixes", "30", "6"),
        ("full-house", "25", "0"),
    ]:
        assert (
            sealed.run("write", box, a).returncode == 0
            and sealed.run("write", box, b).returncode == 0
        )
    assert sealed.rows()[-1]["result"] == "north won, 95 to 6"
    assert (
        sealed.run("show").stdout.splitlines()[-1]
        == "the game is over: north won, 95 to 6"
    )
    assert (
        sealed.run("check").stdout
        == "1 game kept on a card on the record; every one holds.\n"
    )
    assert "the game is over" in sealed.run("write", "extra", "100").stderr
    assert sealed.run("new", "Toy").returncode == 0
    assert (
        sealed.run("check").stdout
        == "2 games kept on a card on the record; every one holds.\n"
    )


def test_a_card_sealed_anew_changes_no_game_already_begun(sealed):
    sealed.run("new", "Toy", "1")
    (sealed.pile / "games" / "cards.md").write_text(
        CARDS.replace("- ones: 0 to 5", "- ones: 0 to 99")
    )
    sealed.seal()
    got = sealed.run("write", "ones", "50")
    assert got.returncode == 2 and "50 isn't a score ones takes: 0 to 5" in got.stderr
    assert sealed.run("check").returncode == 0


def test_what_the_card_doesnt_allow_is_refused_and_writes_nothing(sealed):
    sealed.run("new", "Toy")
    before = len(sealed.rows())
    for argv, why in [
        (("write", "sixes", "7"), "7 isn't a score sixes takes: 0 to 30 by 6"),
        (("write", "sixes", "six"), "six isn't a score sixes takes"),
        (
            ("write", "chance", "5"),
            "chance isn't a box on the card: ones, sixes, full-house, extra",
        ),
        (("new", "Toy"), f"the game opened at row {sealed.game_n()} isn't over"),
    ]:
        got = sealed.run(*argv)
        assert (
            got.returncode == 2
            and why in got.stderr
            and got.stderr.startswith("refused: ")
        ), argv
    assert len(sealed.rows()) == before


@pytest.mark.parametrize("seats", ["0", "9", "two"])
def test_new_refuses_seats_a_game_doesnt_have(sealed, seats):
    before = len(sealed.rows())
    got = sealed.run("new", "Toy", seats)
    assert (
        got.returncode == 2
        and f"{seats} seats: a game seats 1 to 8" in got.stderr
        and len(sealed.rows()) == before
    )


@pytest.mark.parametrize("argv", [("show",), ("write", "ones", "1")])
def test_nothing_is_kept_before_a_game_is_opened(t, argv):
    got = t.run(*argv)
    assert got.returncode == 2 and "no game is open: start one with new" in got.stderr


def test_a_turn_with_no_time_given_is_kept_at_the_time_it_was_written(sealed):
    got = run("--box", str(sealed.box), "new", "Toy", "1")
    assert got.returncode == 0
    got = run("--box", str(sealed.box), "write", "sixes", "6")
    assert got.returncode == 0
    opened, wrote = sealed.rows()[-2:]
    assert (
        opened["ts"] != NOW[1]
        and wrote["ts"] != NOW[1]
        and wrote["ts"] >= opened["ts"] > "2026-12-01"
    )


# ── check ────────────────────────────────────────────────────────────────────
def refused(t, why):
    got = t.run("check")
    assert got.returncode == 2 and why in got.stderr, got.stderr
    again = t.run("show")
    assert (
        again.returncode == 2 and "the games on the record don't hold" in again.stderr
    )


GOOD = {
    "seat": "north",
    "round": 1,
    "into": "sixes",
    "score": 18,
    "made": [],
    "total": 18,
    "result": "on",
}


@pytest.mark.parametrize("field,value,why", [("score", 7, "7 isn't a score sixes takes"), ("total", 99, "that is round 1, 18 in all, on"), ("round", 2, "that is round 1, 18 in all, on"), ("result", "north won", "that is round 1, 18 in all, on"), ("made", ["top-bonus"], "that is round 1, 18 in all, on"), ("seat", "east", "it is north's turn"), ("into", "chance", "chance isn't a box on the card")])  # fmt: skip
def test_check_finds_a_turn_that_doesnt_hold(sealed, field, value, why):
    sealed.run("new", "Toy")
    n = len(sealed.rows())
    sealed.forge(ss.WRITE, game=sealed.game_n(), **{**GOOD, field: value})
    refused(sealed, f"row {n} (game {sealed.game_n()}): {why}")


def test_check_says_the_bonus_a_turn_made(sealed):
    sealed.run("new", "Toy", "1")
    n = len(sealed.rows())
    sealed.forge(ss.WRITE, game=sealed.game_n(), **{**GOOD, "score": 24, "total": 24})
    refused(
        sealed,
        f"row {n} (game {sealed.game_n()}): that is round 1, top-bonus made, 59 in all, on",
    )


def test_check_finds_a_box_written_twice(sealed):
    sealed.run("new", "Toy", "1")
    sealed.run("write", "sixes", "18")
    n = len(sealed.rows())
    sealed.forge(ss.WRITE, game=sealed.game_n(), **{**GOOD, "round": 2, "total": 36})
    refused(
        sealed, f"row {n} (game {sealed.game_n()}): north's sixes is already written in"
    )


def test_check_finds_a_game_opened_on_what_isnt_a_card_or_for_seats_it_cant_have(t):
    t.forge(ss.OPEN, name="x", seats=2, card={"boxes": []})
    refused(
        t, "row 1: its card isn't one: boxes with the scores each takes, and bonuses"
    )


def test_check_finds_a_game_opened_for_seats_it_cant_have(t):
    t.forge(ss.OPEN, name="x", seats=9, card=TOY)
    refused(t, "row 1: a game seats 1 to 8")


def test_check_finds_a_row_whose_game_was_never_opened(t):
    t.forge(ss.WRITE, game=0, **GOOD)
    refused(t, "row 1: its game isn't a game opened before it")


def test_a_row_of_another_games_kind_is_none_of_this_sheets(sealed):
    sealed.run("new", "Toy")
    kernel.append(
        sealed.box,
        NOW[1],
        "yacht-write",
        who="yacht",
        game=sealed.game_n(),
        seat="east",
        score=1,
    )
    assert sealed.run("check").returncode == 0 and sealed.run("show").returncode == 0


def test_check_counts_the_games_that_held_before_the_one_that_doesnt(sealed):
    sealed.run("new", "Toy", "1")
    for box in ("ones", "sixes", "full-house"):
        sealed.run("write", box, "0")
    sealed.run("new", "Toy", "1")
    sealed.forge(ss.WRITE, game=sealed.game_n(), **{**GOOD, "score": 7})
    got = sealed.run("check")
    assert got.stderr.endswith("(1 game before it held)\n")


def test_check_on_a_record_with_no_games_holds(t):
    assert (
        t.run("check").stdout
        == "0 games kept on a card on the record; every one holds.\n"
    )


# ── the command line ─────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "argv",
    [
        (),
        ("deal",),
        ("show", "x"),
        ("check", "x"),
        ("card",),
        ("card", "a", "b"),
        ("new",),
        ("new", "Toy", "2", "3"),
        ("write",),
        ("write", "ones"),
        ("write", "ones", "1", "2"),
    ],
)
def test_a_command_line_that_isnt_one_is_refused(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("score_sheet.py --box DIR") == 5
        and got.stdout == ""
    )


def test_no_box_named_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "score_sheet.py" in got.stderr


def test_a_folder_that_isnt_a_box_is_refused(tmp_path):
    got = run("--box", str(tmp_path), "show")
    assert got.returncode == 2 and "not a kernel box; init first" in got.stderr


def test_a_record_that_doesnt_verify_is_refused(sealed):
    sealed.run("new", "Toy")
    rec = sealed.box / "record.jsonl"
    rec.write_text(rec.read_text().replace('"seats":2', '"seats":3'))
    got = sealed.run("show")
    assert got.returncode == 2 and "the record doesn't verify" in got.stderr
