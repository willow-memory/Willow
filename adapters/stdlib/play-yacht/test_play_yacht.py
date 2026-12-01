"""yacht: the folk game's scoring held to Exercism's cases and to every
roll of five dice, every throw dice's own, and check finding a forged row.
Tables are made up here."""

from __future__ import annotations

import importlib.util
import itertools
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
DICE = HERE.parent / "play-dice" / "play_dice.py"
spec = importlib.util.spec_from_file_location("play_yacht", HERE / "play_yacht.py")
yt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(yt)
kernel = yt.kernel
NOW = ["--now", "2026-12-01T09:00:00Z"]
CASES = json.loads((HERE / "cases.json").read_text())


class Table:
    def __init__(self, tmp: Path):
        pile = tmp / "pile"
        pile.mkdir(parents=True)
        (pile / "a.txt").write_text("x\n")
        self.box = tmp / "box"
        subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(self.box), *NOW, "--pile", str(pile), "--key", str(tmp / "k")],
                       capture_output=True, text=True, check=True)  # fmt: skip

    def run(self, *argv):
        return subprocess.run([sys.executable, str(HERE / "play_yacht.py"), "--box", str(self.box), *argv, *NOW],
                              capture_output=True, text=True, check=False)  # fmt: skip

    def rows(self):
        return kernel.read(self.box / "record.jsonl")[0]

    def game_n(self):
        return [r for r in self.rows() if r["kind"] == yt.OPEN][-1]["n"]

    def game(self):
        """The game on the table, as a turn about to throw its first."""
        rows = self.rows()
        g = yt.replay(rows, yt.games(rows)[-1])
        g.dice, g.throws = None, 0
        return g

    def dice(self):
        return [r for r in self.rows() if r["kind"] == yt.THROW][-1]["dice"]

    def forge(self, kind, **fields):
        kernel.append(self.box, NOW[1], kind, who=yt.WHO, **fields)

    def roll(self, what):
        subprocess.run([sys.executable, str(DICE), "--box", str(self.box), *what, *NOW], capture_output=True, text=True, check=True)  # fmt: skip
        return self.rows()[-1]


@pytest.fixture
def t(tmp_path):
    return Table(tmp_path)


def thrown(dice: str, seats: int = 2) -> yt.Game:
    g = yt.Game(seats)
    g.throw([], [int(d) for d in dice])
    return g


# ── the scoring ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("case", CASES, ids=[c["description"] for c in CASES])
def test_a_box_scores_what_exercisms_case_says(case):
    assert yt.points(case["dice"], case["category"]) == case["expected"]


def test_the_cases_name_every_box_on_the_card():
    assert {c["category"] for c in CASES} == set(yt.BOXES) and len(CASES) == 29


def test_every_roll_of_five_dice_scores_as_the_rules_say():
    """All 7,776 rolls, each box against its rule written out a second way."""
    for dice in itertools.product(range(1, 7), repeat=5):
        d, n = list(dice), Counter(dice)
        for face, box in enumerate(yt.FACES, 1):
            assert yt.points(d, box) == sum(x for x in d if x == face)
        assert yt.points(d, "choice") == sum(d)
        assert yt.points(d, "yacht") == (50 if min(d) == max(d) else 0)
        assert yt.points(d, "little-straight") == (
            30 if set(d) == {1, 2, 3, 4, 5} else 0
        )
        assert yt.points(d, "big-straight") == (30 if set(d) == {2, 3, 4, 5, 6} else 0)
        most, face = max((c, f) for f, c in n.items())
        assert yt.points(d, "four-of-a-kind") == (4 * face if most >= 4 else 0)
        assert yt.points(d, "full-house") == (
            sum(d) if len(n) == 2 and most == 3 else 0
        )


def test_a_box_not_on_the_card_is_refused():
    with pytest.raises(ValueError, match="chance isn't a box on the card"):
        yt.points([1, 2, 3, 4, 5], "chance")


# ── a turn ───────────────────────────────────────────────────────────────────
def test_the_first_throw_of_a_turn_throws_all_five():
    g = yt.Game()
    assert g.wanted([]) == "5d6"
    with pytest.raises(ValueError, match="the first throw of a turn throws all five"):
        g.wanted([6])


def test_a_later_throw_keeps_dice_the_seat_has_and_throws_the_rest():
    g = thrown("66412")
    assert (
        g.wanted([6, 6]) == "3d6"
        and g.wanted([]) == "5d6"
        and g.wanted([2, 1, 4, 6]) == "1d6"
    )
    g.throw([6, 6], [6, 3, 3])
    assert g.dice == [6, 6, 6, 3, 3] and g.throws == 2


@pytest.mark.parametrize("kept", [[5], [6, 6, 6], [1, 1]])
def test_a_die_the_seat_doesnt_have_isnt_kept(kept):
    with pytest.raises(ValueError, match="isn't kept from 6 6 4 1 2"):
        thrown("66412").wanted(kept)


def test_keeping_all_five_leaves_nothing_to_throw():
    with pytest.raises(ValueError, match="nothing to throw"):
        thrown("66412").wanted([6, 6, 4, 1, 2])


def test_a_die_kept_is_a_whole_number():
    with pytest.raises(ValueError, match="a die kept is a face"):
        thrown("66412").wanted(["6"])


def test_a_turn_is_three_throws_and_no_more():
    g = thrown("66412")
    g.throw([], [1, 1, 1, 1, 1])
    g.throw([1, 1], [2, 2, 2])
    assert g.throws == 3
    with pytest.raises(ValueError, match="north has thrown 3 times: score a box"):
        g.wanted([])


def test_a_throw_is_as_many_dice_as_arent_kept():
    with pytest.raises(ValueError, match="the throw is 3d6"):
        thrown("66412").throw([6, 6], [1, 2])


def test_a_box_is_scored_after_a_throw_and_only_once():
    g = yt.Game()
    with pytest.raises(ValueError, match="north hasn't thrown yet"):
        g.score("choice")
    g.throw([], [6, 6, 4, 1, 2])
    assert g.score("sixes") == {"seat": "north", "round": 1, "category": "sixes", "dice": [6, 6, 4, 1, 2], "score": 12, "total": 12}  # fmt: skip
    g.throw([], [1, 1, 1, 1, 1])
    g.score("yacht")
    g.throw([], [6, 6, 6, 6, 6])
    with pytest.raises(ValueError, match="north's sixes is already written in"):
        g.score("sixes")


def test_the_turn_goes_round_the_seats_and_the_round_counts_up():
    g = yt.Game(3)
    seen = []
    for _ in range(4):
        seen.append((yt.SEATS[g.turn], g.round))
        g.throw([], [1, 2, 3, 4, 5])
        g.score("choice" if g.round == 1 else "ones")
    assert seen == [("north", 1), ("east", 1), ("south", 1), ("north", 2)]
    assert g.dice is None and g.throws == 0


def play_out(g: yt.Game, hands: dict[int, str]) -> yt.Game:
    """Every seat throws its hand every turn and fills the card top to bottom."""
    for box in yt.BOXES:
        for s in range(g.seats):
            g.throw([], [int(d) for d in hands[s]])
            g.score(box)
    return g


def test_a_game_is_over_when_every_card_is_full_and_the_most_points_wins():
    g = play_out(yt.Game(2), {0: "66666", 1: "12345"})
    assert g.over and (g.total(0), g.total(1)) == (
        30 + 24 + 30 + 50,
        1 + 2 + 3 + 4 + 5 + 30 + 15,
    )
    assert g.result() == "north won, 134 to 60"
    for doing in (lambda: g.wanted([]), lambda: g.score("choice")):
        with pytest.raises(ValueError, match="the game is over"):
            doing()


def test_three_seats_are_told_every_score_behind_the_winner():
    g = play_out(yt.Game(3), {0: "12345", 1: "66666", 2: "11111"})
    assert g.result() == "east won, 134 to 64, 60"


def test_seats_level_at_the_end_tie():
    assert (
        play_out(yt.Game(2), {0: "12345", 1: "12345"}).result()
        == "north and east tied on 60"
    )


def test_one_seat_plays_alone_for_a_score():
    g = play_out(yt.Game(1), {0: "66666"})
    assert g.result() == "north finished on 134" and yt.Game(1).result() == "on"


@pytest.mark.parametrize("seats", [0, 5, None, "2", True])
def test_a_game_seats_one_to_four(seats):
    with pytest.raises(ValueError, match="a game seats 1 to 4"):
        yt.Game(seats)


# ── on the record ────────────────────────────────────────────────────────────
def test_new_throws_five_as_dices_own_row(t):
    got = t.run("new")
    assert got.returncode == 0 and "new game at row 1, 2 seats" in got.stdout
    op, roll, throw = t.rows()[1:]
    assert (op["kind"], op["seats"], op["boxes"]) == (yt.OPEN, 2, list(yt.BOXES))
    assert (roll["kind"], roll["dice"], roll["generator"]) == (
        "roll",
        "5d6",
        "sha256-stream/v1",
    )
    assert throw["kind"] == yt.THROW and throw["roll"] == roll["n"] == throw["n"] - 1
    assert throw["dice"] == yt.faces_of(roll) and throw["kept"] == []
    assert (throw["seat"], throw["round"], throw["throw"], throw["game"]) == (
        "north",
        1,
        1,
        op["n"],
    )
    assert (
        f"north: {' '.join(map(str, throw['dice']))}   (2 throws left, or score a box)"
        in got.stdout
    )


def test_new_seats_as_many_as_asked(t):
    assert "3 seats" in t.run("new", "3").stdout and t.rows()[1]["seats"] == 3


def test_one_seat_is_said_as_one(t):
    assert "new game at row 1, 1 seat\n" in t.run("new", "1").stdout


def test_roll_keeps_the_faces_named_and_throws_the_rest(t):
    t.run("new")
    keep = t.dice()[:2]
    got = t.run("roll", *map(str, keep))
    roll, throw = t.rows()[-2:]
    assert got.returncode == 0 and roll["dice"] == "3d6"
    assert (
        throw["kept"] == keep
        and throw["dice"] == keep + yt.faces_of(roll)
        and throw["throw"] == 2
    )
    assert (
        "(1 throw left, or score a box)" in got.stdout
        and f"(row {throw['n']})" in got.stdout
    )
    got = t.run("roll")
    assert t.rows()[-2]["dice"] == "5d6" and "(score a box)" in got.stdout


def test_score_writes_the_box_and_throws_for_the_next_seat(t):
    t.run("new")
    dice = t.dice()
    got = t.run("score", "choice")
    score, _, throw = t.rows()[-3:]
    assert got.returncode == 0
    assert (score["kind"], score["category"], score["dice"], score["score"], score["total"]) == (yt.SCORE, "choice", dice, sum(dice), sum(dice))  # fmt: skip
    assert (score["seat"], score["round"], score["result"]) == ("north", 1, "on")
    assert (throw["seat"], throw["throw"], throw["round"]) == ("east", 1, 1)
    assert (
        f"north writes {sum(dice)} in choice, {sum(dice)} in all   (row {score['n']})"
        in got.stdout
    )
    assert "round 1 of 12, east:" in got.stdout


def test_show_prints_every_card_and_whose_throw_it_is(t):
    t.run("new")
    dice = t.dice()
    t.run("score", "choice")
    out = t.run("show").stdout.splitlines()
    assert out[0].split() == ["north", "east"]
    assert [ln.split()[0] for ln in out[1:13]] == list(yt.BOXES)
    assert out[11].split() == ["choice", str(sum(dice)), "."] and out[1].split() == [
        "ones",
        ".",
        ".",
    ]
    assert out[13].split() == ["total", str(sum(dice)), "0"]
    assert out[-1].startswith("round 1 of 12, east: ")


def test_a_whole_game_played_to_its_end_holds(t):
    t.run("new")
    for box in yt.BOXES:
        for _ in range(2):
            assert t.run("roll").returncode == 0
            assert t.run("score", box).returncode == 0
    rows = t.rows()
    last = rows[-1]
    assert last["kind"] == yt.SCORE and last["result"] != "on"
    assert (
        sum(r["kind"] == yt.SCORE for r in rows) == 24
        and sum(r["kind"] == "roll" for r in rows) == 48
    )
    assert f"the game is over: {last['result']}" in t.run("show").stdout
    assert t.run("check").stdout == "1 game of yacht on the record; every one holds.\n"
    assert (
        "the game is over" in t.run("roll").stderr
        and "the game is over" in t.run("score", "choice").stderr
    )
    assert t.run("new").returncode == 0
    assert t.run("check").stdout == "2 games of yacht on the record; every one holds.\n"


def test_what_the_rules_dont_allow_is_refused_and_writes_nothing(t):
    t.run("new")
    have = t.dice()
    absent = next(f for f in range(1, 7) if f not in have)
    before = len(t.rows())
    for argv, why in [
        (("roll", str(absent)), "isn't kept from"),
        (("roll", *map(str, have)), "nothing to throw"),
        (("roll", "7"), "the dice kept are faces, like roll 6 6"),
        (("roll", "66"), "the dice kept are faces"),
        (("score", "chance"), "chance isn't a box on the card"),
        (("new",), "the game opened at row 1 isn't over"),
    ]:
        got = t.run(*argv)
        assert (
            got.returncode == 2
            and why in got.stderr
            and got.stderr.startswith("refused: ")
        ), argv
    assert len(t.rows()) == before
    t.run("roll")
    t.run("roll")
    got = t.run("roll")
    assert got.returncode == 2 and "north has thrown 3 times" in got.stderr
    t.run("score", "choice")
    t.run("score", "ones")
    got = t.run("score", "choice")
    assert got.returncode == 2 and "north's choice is already written in" in got.stderr


@pytest.mark.parametrize("seats", ["0", "5", "two"])
def test_new_refuses_seats_a_game_doesnt_have(t, seats):
    got = t.run("new", seats)
    assert (
        got.returncode == 2
        and f"{seats} seats: a game seats 1 to 4" in got.stderr
        and len(t.rows()) == 1
    )


@pytest.mark.parametrize("argv", [("show",), ("roll",), ("score", "choice")])
def test_nothing_is_played_before_a_game_is_opened(t, argv):
    got = t.run(*argv)
    assert got.returncode == 2 and "no game is open: start one with new" in got.stderr


# ── check ────────────────────────────────────────────────────────────────────
def refused(t, why):
    got = t.run("check")
    assert got.returncode == 2 and why in got.stderr, got.stderr
    again = t.run("show")
    assert (
        again.returncode == 2 and "the games on the record don't hold" in again.stderr
    )


def test_check_finds_a_box_scored_for_more_than_the_dice_give(t):
    t.run("new")
    dice = t.dice()
    t.forge(yt.SCORE, game=t.game_n(), seat="north", round=1, category="choice", dice=dice, score=sum(dice) + 1, total=sum(dice) + 1, result="on")  # fmt: skip
    refused(
        t,
        f"row 4 (game 1): the dice give {sum(dice)} in choice, {sum(dice)} in all, on (0 games before it held)",
    )


@pytest.mark.parametrize(
    "field,value",
    [("dice", [6, 6, 6, 6, 6]), ("total", 999), ("round", 2), ("result", "north won")],
)
def test_check_finds_a_score_row_that_says_what_didnt_happen(t, field, value):
    t.run("new")
    dice = t.dice()
    said = {"seat": "north", "round": 1, "category": "choice", "dice": dice, "score": sum(dice), "total": sum(dice), "result": "on"}  # fmt: skip
    t.forge(yt.SCORE, game=t.game_n(), **{**said, field: value})
    refused(t, "row 4 (game 1): the dice give")


def test_check_finds_a_row_out_of_turn(t):
    t.run("new")
    dice = t.dice()
    t.forge(yt.SCORE, game=t.game_n(), seat="east", round=1, category="choice", dice=dice, score=sum(dice), total=sum(dice), result="on")  # fmt: skip
    refused(t, "row 4 (game 1): it is north's turn")


def test_check_finds_a_box_written_twice(t):
    t.run("new", "1")
    t.run("score", "choice")
    dice = t.dice()
    n = len(t.rows())
    t.forge(yt.SCORE, game=t.game_n(), seat="north", round=2, category="choice", dice=dice, score=sum(dice), total=sum(dice), result="on")  # fmt: skip
    refused(t, f"row {n} (game 1): north's choice is already written in")


def test_check_finds_a_throw_with_no_dice_row_straight_before_it(t):
    t.run("new")
    t.forge(
        yt.THROW,
        game=t.game_n(),
        seat="north",
        round=1,
        throw=2,
        kept=[],
        roll=2,
        dice=t.dice(),
    )
    refused(t, "row 4 (game 1): its dice aren't a 5d6 throw straight before it")


def test_check_finds_a_throw_of_the_wrong_number_of_dice(t):
    t.run("new")
    keep = t.dice()[:2]
    roll = t.roll(["roll", "5d6"])
    t.forge(yt.THROW, game=t.game_n(), seat="north", round=1, throw=2, kept=keep, roll=roll["n"], dice=keep + yt.faces_of(roll)[:3])  # fmt: skip
    refused(t, "row 5 (game 1): its dice aren't a 3d6 throw straight before it")


def test_check_finds_dice_that_arent_what_was_thrown(t):
    t.run("new")
    roll = t.roll(["roll", "5d6"])
    wrong = [f % 6 + 1 for f in yt.faces_of(roll)]
    t.forge(
        yt.THROW,
        game=t.game_n(),
        seat="north",
        round=1,
        throw=2,
        kept=[],
        roll=roll["n"],
        dice=wrong,
    )
    refused(
        t,
        "row 5 (game 1): it is throw 2 of round 1: "
        + " ".join(map(str, yt.faces_of(roll))),
    )


@pytest.mark.parametrize("field,value", [("round", 2), ("throw", 1)])
def test_check_finds_a_throw_numbered_wrongly(t, field, value):
    t.run("new")
    roll = t.roll(["roll", "5d6"])
    said = {
        "seat": "north",
        "round": 1,
        "throw": 2,
        "kept": [],
        "roll": roll["n"],
        "dice": yt.faces_of(roll),
    }
    t.forge(yt.THROW, game=t.game_n(), **{**said, field: value})
    refused(t, "row 5 (game 1): it is throw 2 of round 1")


def test_check_finds_kept_dice_the_seat_never_had(t):
    t.run("new")
    absent = next(f for f in range(1, 7) if f not in t.dice())
    roll = t.roll(["roll", "4d6"])
    t.forge(yt.THROW, game=t.game_n(), seat="north", round=1, throw=2, kept=[absent], roll=roll["n"], dice=[absent, *yt.faces_of(roll)])  # fmt: skip
    refused(t, f"row 5 (game 1): {absent} isn't kept from")


def test_check_finds_a_throw_that_doesnt_say_what_it_kept(t):
    t.run("new")
    roll = t.roll(["roll", "5d6"])
    t.forge(
        yt.THROW,
        game=t.game_n(),
        seat="north",
        round=1,
        throw=2,
        roll=roll["n"],
        dice=yt.faces_of(roll),
    )
    refused(t, "row 5 (game 1): a throw says the dice kept, a list")


def test_check_finds_said_dice_in_a_game_thrown_on_the_record(t):
    t.run("new")
    keep = t.dice()[:2]
    roll = t.roll(["said", "3d6", "6,6,6"])
    t.forge(
        yt.THROW,
        game=t.game_n(),
        seat="north",
        round=1,
        throw=2,
        kept=keep,
        roll=roll["n"],
        dice=[*keep, 6, 6, 6],
    )
    refused(
        t,
        "row 5 (game 1): its dice were said at the table, and this game's are thrown on the record",
    )


def test_check_finds_dice_thrown_on_the_record_in_a_game_of_the_tables_own(t):
    t.run("new", "--said")
    roll = t.roll(["roll", "5d6"])
    t.forge(
        yt.THROW,
        game=t.game_n(),
        seat="north",
        round=1,
        throw=1,
        kept=[],
        roll=roll["n"],
        dice=yt.faces_of(roll),
    )
    refused(
        t,
        "row 3 (game 1): its dice were thrown on the record, and this game's are said at the table",
    )


def test_a_roll_said_beside_the_games_is_dices_own_business(t):
    t.run("new")
    t.roll(["said", "5d6", "6,6,6,6,6"])
    assert t.run("check").returncode == 0


def test_check_finds_a_game_that_doesnt_say_whose_dice_it_plays_with(t):
    t.forge(yt.OPEN, seats=2, throws="paper", boxes=list(yt.BOXES))
    refused(
        t,
        "row 1: a game's dice are the record's, said at the table, or written a turn at a time",
    )


def test_a_game_opened_before_tables_had_their_own_dice_is_thrown_on_the_record(t):
    t.forge(yt.OPEN, seats=1, boxes=list(yt.BOXES))
    assert (
        t.run("check").returncode == 0
        and yt.replay(t.rows(), yt.games(t.rows())[0]).table is False
    )


# ── the table's own dice ─────────────────────────────────────────────────────
def test_new_said_opens_a_game_and_throws_nothing(t):
    got = t.run("new", "3", "--said")
    rows = t.rows()
    assert (
        got.returncode == 0
        and len(rows) == 2
        and rows[1]["throws"] == "said"
        and rows[1]["seats"] == 3
    )
    assert (
        got.stdout
        == "new game at row 1, 3 seats, the table's own dice\nround 1 of 12, north to throw: roll --said F,F,F,F,F\n"
    )
    assert (
        t.run("show").stdout.splitlines()[-1]
        == "round 1 of 12, north to throw: roll --said F,F,F,F,F"
    )


def test_a_game_thrown_on_the_record_says_so_in_its_first_row(t):
    t.run("new")
    assert t.rows()[1]["throws"] == "record"


def test_dice_said_are_kept_as_said_and_played_like_any(t):
    t.run("new", "--said")
    got = t.run("roll", "--said", "6,6,1,2,3")
    roll, throw = t.rows()[-2:]
    assert (
        got.returncode == 0
        and (roll["kind"], roll["dice"], roll["generator"]) == ("roll", "5d6", "said")
        and "seed" not in roll
    )
    assert (throw["dice"], throw["kept"], throw["roll"], throw["throw"]) == (
        [6, 6, 1, 2, 3],
        [],
        roll["n"],
        1,
    )
    assert "north: 6 6 1 2 3   (2 throws left, or score a box)" in got.stdout
    t.run("roll", "6", "6", "--said", "6,3,3")
    roll, throw = t.rows()[-2:]
    assert (
        roll["dice"] == "3d6"
        and throw["dice"] == [6, 6, 6, 3, 3]
        and throw["kept"] == [6, 6]
    )
    got = t.run("score", "full-house")
    assert "north writes 24 in full-house" in got.stdout and len(t.rows()) == 7
    assert (
        got.stdout.splitlines()[-1]
        == "round 1 of 12, east to throw: roll --said F,F,F,F,F"
    )


def test_a_whole_game_of_the_tables_own_dice_holds(t):
    t.run("new", "1", "--said")
    for box in yt.BOXES:
        assert t.run("roll", "--said", "6,6,6,6,6").returncode == 0
        assert t.run("score", box).returncode == 0
    assert t.rows()[-1]["result"] == "north finished on 134"
    assert sum(r["kind"] == "roll" and r["generator"] == "said" for r in t.rows()) == 12
    assert t.run("check").stdout == "1 game of yacht on the record; every one holds.\n"


def test_a_table_says_its_dice_and_says_as_many_as_it_threw(t):
    t.run("new", "--said")
    for argv, why in [
        (
            ("roll",),
            "this table throws its own dice: say them, --said FACES, 5 of them",
        ),
        (("roll", "--said", "6,6,1"), "the throw is 5d6: say 5 faces"),
        (
            ("roll", "6", "--said", "1,2,3,4"),
            "the first throw of a turn throws all five",
        ),
        (("score", "choice"), "north hasn't thrown yet"),
    ]:
        got = t.run(*argv)
        assert got.returncode == 2 and why in got.stderr, argv
    assert len(t.rows()) == 2
    t.run("roll", "--said", "6,6,1,2,3")
    got = t.run("roll", "6", "6")
    assert got.returncode == 2 and "say them, --said FACES, 3 of them" in got.stderr
    got = t.run("roll", "6", "6", "--said", "1,2")
    assert (
        got.returncode == 2
        and "the throw is 3d6: say 3 faces" in got.stderr
        and len(t.rows()) == 4
    )


def test_a_game_thrown_on_the_record_takes_no_said_dice(t):
    t.run("new")
    before = len(t.rows())
    got = t.run("roll", "--said", "6,6,6,6,6")
    assert (
        got.returncode == 2
        and "this game's dice are thrown on the record, not said" in got.stderr
    )
    assert len(t.rows()) == before


@pytest.mark.parametrize("argv", [("roll", "--said"), ("roll", "--said", "7,1,1,1,1"), ("roll", "--said", "1 2 3"), ("new", "--said", "1,2"), ("show", "--said"), ("check", "--said"), ("score", "choice", "--said")])  # fmt: skip
def test_said_is_faces_with_commas_and_only_where_dice_are_thrown(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("play_yacht.py --box DIR") == 6
        and len(t.rows()) == 1
    )


def test_check_finds_a_row_whose_game_was_never_opened(t):
    t.forge(yt.SCORE, game=0, seat="north", round=1, category="choice", dice=[1, 1, 1, 1, 1], score=5, total=5, result="on")  # fmt: skip
    refused(t, "row 1: its game isn't a game opened before it")


def test_check_finds_a_game_opened_for_seats_it_cant_have(t):
    t.forge(yt.OPEN, seats=9, boxes=list(yt.BOXES))
    refused(t, "row 1: a game seats 1 to 4")


def test_check_on_a_record_with_no_games_holds(t):
    assert t.run("check").stdout == "0 games of yacht on the record; every one holds.\n"


def test_a_row_of_another_games_kind_is_none_of_this_games(t):
    t.run("new")
    kernel.append(
        t.box,
        NOW[1],
        "liars-dice-bid",
        who="liars-dice",
        game=t.game_n(),
        seat="east",
        quantity=1,
        face=2,
    )
    assert t.run("check").returncode == 0 and t.run("show").returncode == 0


@pytest.mark.parametrize("body,said", [("import sys\nprint('no dice today', file=sys.stderr)\nraise SystemExit(2)\n", "no dice today"), ("print('threw nothing')\n", "threw nothing")])  # fmt: skip
def test_a_throw_dice_refuses_or_doesnt_write_is_not_played(
    t, tmp_path, monkeypatch, body, said
):
    t.run("new", "1")
    g = t.game()
    fake = tmp_path / "dice.py"
    fake.write_text(body)
    monkeypatch.setattr(yt, "DICE", fake)
    before = len(t.rows())
    with pytest.raises(RuntimeError, match=f"dice refused the throw: {said}"):
        yt.throw_dice(t.box, t.game_n(), g, [], NOW[1])
    assert len(t.rows()) == before


# ── written a turn at a time ─────────────────────────────────────────────────
def test_a_box_can_hold_only_what_five_dice_make_there():
    assert yt.possible("sixes") == {0, 6, 12, 18, 24, 30} and yt.possible("ones") == {
        0,
        1,
        2,
        3,
        4,
        5,
    }
    assert yt.possible("yacht") == {0, 50} and yt.possible("little-straight") == {
        0,
        30,
    } == yt.possible("big-straight")
    assert yt.possible("four-of-a-kind") == {0, 4, 8, 12, 16, 20, 24} and yt.possible(
        "choice"
    ) == set(range(5, 31))
    assert yt.possible("full-house") == {0} | {
        3 * a + 2 * b for a in range(1, 7) for b in range(1, 7) if a != b
    }
    assert 25 not in yt.possible("full-house") and 28 in yt.possible("full-house")
    with pytest.raises(ValueError, match="chance isn't a box on the card"):
        yt.possible("chance")


def test_a_turn_written_fills_its_box_and_passes_the_turn():
    g = yt.Game(2, "written")
    assert g.write("sixes", 18) == {
        "seat": "north",
        "round": 1,
        "category": "sixes",
        "score": 18,
        "total": 18,
    }
    assert (g.turn, g.round, g.cards[0]) == (1, 1, {"sixes": 18})
    assert g.write("full-house", 0)["seat"] == "east" and (g.turn, g.round) == (0, 2)


@pytest.mark.parametrize("box,score,why", [("full-house", 25, "25 isn't a score five dice can make in full-house: 0, 7, 8, 9, 11"), ("sixes", 7, "7 isn't a score five dice can make in sixes: 0, 6, 12, 18, 24, 30"), ("yacht", "50", "50 isn't a score five dice can make in yacht: 0, 50"), ("yacht", True, "True isn't a score"), ("chance", 5, "chance isn't a box on the card")])  # fmt: skip
def test_a_score_the_box_cant_hold_isnt_written(box, score, why):
    g = yt.Game(1, "written")
    with pytest.raises(ValueError, match=why):
        g.write(box, score)
    assert g.cards == [{}] and g.round == 1


def test_a_box_is_written_once_and_a_full_card_ends_the_game():
    g = yt.Game(1, "written")
    g.write("sixes", 30)
    with pytest.raises(ValueError, match="north's sixes is already written in"):
        g.write("sixes", 24)
    for box in yt.BOXES:
        if box != "sixes":
            g.write(box, min(yt.possible(box)))
    assert g.over and g.result() == "north finished on 35"
    with pytest.raises(ValueError, match="the game is over"):
        g.write("ones", 0)


def test_a_game_is_written_or_thrown_and_not_both():
    g = yt.Game(1, "written")
    for doing in (
        lambda: g.wanted([]),
        lambda: g.throw([], [1, 2, 3, 4, 5]),
        lambda: g.score("choice"),
    ):
        with pytest.raises(
            ValueError, match="this game is written a turn at a time: write BOX SCORE"
        ):
            doing()
    for how in ("record", "said"):
        with pytest.raises(
            ValueError, match="this game's dice are on the record: score BOX"
        ):
            yt.Game(1, how).write("sixes", 6)
    with pytest.raises(
        ValueError,
        match="a game's dice are the record's, said at the table, or written",
    ):
        yt.Game(1, "paper")
    assert (yt.Game().how, yt.Game(1, "said").table, yt.Game(1, "written").written, yt.Game().written, yt.Game().table) == ("record", True, True, False, False)  # fmt: skip


def test_new_written_opens_a_game_and_throws_nothing(t):
    got = t.run("new", "2", "--written")
    assert (
        got.returncode == 0
        and len(t.rows()) == 2
        and t.rows()[1]["throws"] == "written"
    )
    assert (
        got.stdout
        == "new game at row 1, 2 seats, written a turn at a time\nround 1 of 12, north to write: write BOX SCORE\n"
    )


def test_write_keeps_the_turn_as_one_row(t):
    t.run("new", "--written")
    got = t.run("write", "sixes", "18")
    row = t.rows()[-1]
    assert got.returncode == 0 and len(t.rows()) == 3
    assert {k: row[k] for k in ("kind", "seat", "round", "category", "score", "total", "result", "game")} == {"kind": yt.WRITE, "seat": "north", "round": 1, "category": "sixes", "score": 18, "total": 18, "result": "on", "game": 1}  # fmt: skip
    assert (
        got.stdout
        == "north writes 18 in sixes, 18 in all   (row 2)\nround 1 of 12, east to write: write BOX SCORE\n"
    )
    shown = t.run("show").stdout.splitlines()
    assert (
        shown[6].split() == ["sixes", "18", "."]
        and shown[-1] == "round 1 of 12, east to write: write BOX SCORE"
    )


def test_a_whole_game_written_holds(t):
    t.run("new", "2", "--written")
    for box in yt.BOXES:
        for seat in range(2):
            assert (
                yt.main(
                    [
                        "--box",
                        str(t.box),
                        "write",
                        box,
                        str(max(yt.possible(box)) if seat else min(yt.possible(box))),
                        *NOW,
                    ]
                )
                == 0
            )
    last = t.rows()[-1]
    assert last["result"] == "east won, 297 to 5" and not any(
        r["kind"] == "roll" for r in t.rows()
    )
    assert (
        t.run("show").stdout.splitlines()[-1] == "the game is over: east won, 297 to 5"
    )
    assert t.run("check").stdout == "1 game of yacht on the record; every one holds.\n"
    assert "the game is over" in t.run("write", "ones", "0").stderr


def test_what_a_written_game_doesnt_allow_is_refused_and_writes_nothing(t):
    t.run("new", "--written")
    for argv, why in [
        (
            ("write", "full-house", "25"),
            "25 isn't a score five dice can make in full-house",
        ),
        (("write", "sixes", "six"), "six isn't a score five dice can make in sixes"),
        (("write", "chance", "5"), "chance isn't a box on the card"),
        (("roll",), "this game is written a turn at a time: write BOX SCORE"),
        (("roll", "--said", "1,2,3,4,5"), "this game is written a turn at a time"),
        (("score", "choice"), "this game is written a turn at a time"),
    ]:
        got = t.run(*argv)
        assert got.returncode == 2 and why in got.stderr, argv
    assert len(t.rows()) == 2
    t.run("write", "sixes", "6")
    t.run("write", "sixes", "6")
    assert "north's sixes is already written in" in t.run("write", "sixes", "12").stderr


def test_a_game_on_the_record_takes_no_written_turn(t):
    t.run("new")
    before = len(t.rows())
    got = t.run("write", "sixes", "6")
    assert (
        got.returncode == 2
        and "this game's dice are on the record: score BOX" in got.stderr
        and len(t.rows()) == before
    )


def test_write_is_refused_before_a_game_is_opened(t):
    assert "no game is open: start one with new" in t.run("write", "sixes", "6").stderr


@pytest.mark.parametrize(
    "field,value",
    [
        ("score", 25),
        ("total", 99),
        ("round", 2),
        ("result", "north won"),
        ("seat", "east"),
        ("category", "chance"),
    ],
)
def test_check_finds_a_written_turn_that_doesnt_hold(t, field, value):
    t.run("new", "--written")
    said = {
        "seat": "north",
        "round": 1,
        "category": "full-house",
        "score": 28,
        "total": 28,
        "result": "on",
    }
    t.forge(yt.WRITE, game=t.game_n(), **{**said, field: value})
    refused(t, "row 2 (game 1): ")


def test_check_finds_a_written_turn_in_a_game_on_the_record(t):
    t.run("new")
    n = len(t.rows())
    t.forge(
        yt.WRITE,
        game=t.game_n(),
        seat="north",
        round=1,
        category="sixes",
        score=6,
        total=6,
        result="on",
    )
    refused(t, f"row {n} (game 1): this game's dice are on the record: score BOX")


@pytest.mark.parametrize("argv", [("new", "--said", "--written"), ("write", "sixes"), ("write", "sixes", "6", "7"), ("write", "sixes", "6", "--written"), ("show", "--written"), ("roll", "--written"), ("write", "sixes", "6", "--said", "1,2")])  # fmt: skip
def test_written_is_said_once_when_a_game_is_opened(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("play_yacht.py --box DIR") == 6
        and len(t.rows()) == 1
    )


# ── the command line ─────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "argv",
    [
        (),
        ("deal",),
        ("show", "x"),
        ("check", "x"),
        ("new", "2", "3"),
        ("score",),
        ("score", "a", "b"),
        ("roll", "1", "2", "3", "4", "5", "6"),
    ],
)
def test_a_command_line_that_isnt_one_is_refused(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("play_yacht.py --box DIR") == 6
        and got.stdout == ""
    )


def test_no_box_named_is_refused_and_names_the_script():
    got = subprocess.run(
        [sys.executable, str(HERE / "play_yacht.py")], capture_output=True, text=True
    )
    assert got.returncode == 2 and "play_yacht.py" in got.stderr


def test_a_folder_that_isnt_a_box_is_refused(tmp_path):
    got = subprocess.run([sys.executable, str(HERE / "play_yacht.py"), "--box", str(tmp_path), "new"], capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 2 and "not a kernel box; init first" in got.stderr


def test_a_record_that_doesnt_verify_is_refused(t):
    t.run("new")
    rec = t.box / "record.jsonl"
    rec.write_text(rec.read_text().replace('"seats":2', '"seats":3'))
    got = t.run("show")
    assert got.returncode == 2 and "the record doesn't verify" in got.stderr
