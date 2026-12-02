"""ten-thousand: one family's table held (five dice, 500 to get on the
board, the game stopping at 10,000), every throw dice's own, and check
finding a forged row. Tables are made up here."""

from __future__ import annotations

import importlib.util
import itertools
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
DICE = HERE.parent / "play-dice" / "play_dice.py"
spec = importlib.util.spec_from_file_location(
    "play_ten_thousand", HERE / "play_ten_thousand.py"
)
tt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tt)
kernel = tt.kernel
NOW = ["--now", "2026-12-01T09:00:00Z"]


class Table:
    def __init__(self, tmp: Path):
        pile = tmp / "pile"
        pile.mkdir(parents=True)
        (pile / "a.txt").write_text("x\n")
        self.box = tmp / "box"
        subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(self.box), *NOW, "--pile", str(pile), "--key", str(tmp / "k")],
                       capture_output=True, text=True, check=True)  # fmt: skip

    def run(self, *argv):
        return subprocess.run([sys.executable, str(HERE / "play_ten_thousand.py"), "--box", str(self.box), *argv, *NOW],
                              capture_output=True, text=True, check=False)  # fmt: skip

    def rows(self):
        return kernel.read(self.box / "record.jsonl")[0]

    def game_n(self):
        return [r for r in self.rows() if r["kind"] == tt.OPEN][-1]["n"]

    def game(self) -> tt.Game:
        rows = self.rows()
        return tt.replay(rows, tt.games(rows)[-1])

    def forge(self, kind, **fields):
        kernel.append(self.box, NOW[1], kind, who=tt.WHO, **fields)

    def roll(self, what):
        subprocess.run([sys.executable, str(DICE), "--box", str(self.box), *what, *NOW], capture_output=True, text=True, check=True)  # fmt: skip
        return self.rows()[-1]


@pytest.fixture
def t(tmp_path):
    return Table(tmp_path)


def one(dice: list[int]) -> list[int]:
    """The fewest dice of a throw that score together: a 1 or a 5, or the three."""
    took = tt.best(dice)
    lone = [d for d in took if d in (1, 5)][:1]
    return lone or took[:3]


def thrown(dice: str, seats: int = 2) -> tt.Game:
    g = tt.Game(seats)
    g.throw([int(d) for d in dice])
    return g


# ── what scores ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "aside,want",
    [
        ("1", 100), ("5", 50), ("15", 150), ("11", 200), ("55", 100),
        ("111", 1000), ("222", 200), ("333", 300), ("444", 400), ("555", 500), ("666", 600),
        ("1111", 1100), ("11111", 1200), ("5555", 550), ("55555", 600),
        ("66615", 750), ("11155", 1100), ("22211", 400),
        ("12345", 500), ("23456", 500), ("54321", 500), ("1115", 1050),
    ],
)  # fmt: skip
def test_dice_set_aside_score_as_the_family_plays_it(aside, want):
    assert tt.points([int(d) for d in aside]) == want


@pytest.mark.parametrize(
    "aside,face",
    [
        ("6666", 6),
        ("2", 2),
        ("22", 2),
        ("1234", 2),
        ("12346", 2),
        ("3335", 0),
        ("44444", 4),
        ("16", 6),
    ],
)
def test_a_die_that_doesnt_score_isnt_set_aside(aside, face):
    if face:
        with pytest.raises(
            ValueError, match=f"a {face} doesn't score on its own: three of them do"
        ):
            tt.points([int(d) for d in aside])
    else:
        assert tt.points([int(d) for d in aside]) == 350


def test_nothing_set_aside_is_refused():
    with pytest.raises(ValueError, match="set aside at least one die that scores"):
        tt.points([])


def by_parts(dice: tuple) -> int | None:
    """The rules written a second way: the most a set of dice makes when
    split into a 1, a 5, three of a face or a straight of five, every die
    used; None when they can't be split so."""
    if not dice:
        return 0
    if len(dice) == 5 and sorted(dice) in ([1, 2, 3, 4, 5], [2, 3, 4, 5, 6]):
        return 500
    ways, first, rest = [], dice[0], list(dice[1:])
    if first in (1, 5):
        ways.append(((100 if first == 1 else 50), tuple(rest)))
    if rest.count(first) >= 2:
        left = list(rest)
        left.remove(first)
        left.remove(first)
        ways.append(((1000 if first == 1 else 100 * first), tuple(left)))
    got = [p + more for p, left in ways if (more := by_parts(left)) is not None]
    return max(got) if got else None


def test_every_throw_and_every_way_of_setting_dice_aside_scores_as_the_rules_say():
    """All 9,330 throws of one to five dice, and each choice of dice from
    them, against the rules written a second way."""
    throws = checked = 0
    for n in range(1, 6):
        for dice in itertools.product(range(1, 7), repeat=n):
            throws += 1
            most = 0
            for k in range(1, n + 1):
                for pick in set(itertools.combinations(sorted(dice), k)):
                    want = by_parts(pick)
                    checked += 1
                    if want is None:
                        with pytest.raises(ValueError):
                            tt.points(list(pick))
                    else:
                        assert tt.points(list(pick)) == want, pick
                        most = max(most, want)
            took = tt.best(list(dice))
            assert not (Counter(took) - Counter(dice))
            assert (tt.points(took) if took else 0) == most, dice
    assert throws == 9330 and checked > 40000


def test_best_takes_three_of_a_face_and_leaves_a_fourth_that_doesnt_score():
    assert tt.best([6, 6, 6, 6, 2]) == [6, 6, 6] and tt.best([2, 3, 4, 6, 6]) == []
    assert tt.best([1, 1, 1, 1, 5]) == [1, 1, 1, 1, 5] and tt.best([3, 5, 2, 1, 2]) == [
        5,
        1,
    ]
    assert tt.best([2, 3, 4, 5, 6]) == [2, 3, 4, 5, 6]


# ── a turn ───────────────────────────────────────────────────────────────────
def test_a_turn_starts_with_all_five():
    g = tt.Game()
    assert g.wanted() == "5d6"
    assert g.throw([1, 5, 2, 3, 3]) == {
        "seat": "north",
        "dice": [1, 5, 2, 3, 3],
        "bust": False,
    }
    with pytest.raises(
        ValueError, match="north has a throw on the table: keep or bank"
    ):
        g.wanted()


def test_keep_sets_dice_aside_and_leaves_the_rest_to_throw():
    g = thrown("15233")
    assert g.keep([1]) == {
        "seat": "north",
        "aside": [1],
        "points": 100,
        "pot": 100,
        "hand": 4,
    }
    assert g.wanted() == "4d6" and g.dice is None
    g.throw([5, 5, 2, 3])
    assert g.keep([5, 5]) == {
        "seat": "north",
        "aside": [5, 5],
        "points": 100,
        "pot": 200,
        "hand": 2,
    }


def test_all_five_set_aside_are_all_five_thrown_again():
    g = thrown("11155")
    assert (
        g.keep([1, 1, 1, 5, 5])["hand"] == 5 and g.wanted() == "5d6" and g.pot == 1100
    )
    g = thrown("15233")
    g.keep([1, 5])
    g.throw([3, 3, 3])
    assert g.keep([3, 3, 3]) == {
        "seat": "north",
        "aside": [3, 3, 3],
        "points": 300,
        "pot": 450,
        "hand": 5,
    }


def test_a_throw_is_as_many_dice_as_the_seat_has_left():
    g = thrown("15233")
    g.keep([1, 5])
    with pytest.raises(ValueError, match="the throw is 3d6"):
        g.throw([1, 1])


@pytest.mark.parametrize("aside,why", [([4], "4 isn't in the throw, 1 5 2 3 3"), ([1, 1], "1 1 isn't in the throw"), ([2], "a 2 doesn't score on its own"), ([], "set aside at least one die"), (["1"], "a die set aside is a face")])  # fmt: skip
def test_only_dice_in_the_throw_that_score_are_set_aside(aside, why):
    for doing in ("keep", "bank"):
        g = thrown("15233")
        with pytest.raises(ValueError, match=why):
            getattr(g, doing)(aside)
        assert g.dice == [1, 5, 2, 3, 3] and g.pot == 0


def test_nothing_is_set_aside_before_a_throw():
    for doing in ("keep", "bank"):
        with pytest.raises(ValueError, match="no throw is on the table"):
            getattr(tt.Game(), doing)([1])


def test_a_throw_with_nothing_in_it_ends_the_turn_and_loses_its_points():
    g = thrown("15233")
    g.keep([1, 5])
    assert g.throw([2, 3, 4]) == {
        "seat": "north",
        "dice": [2, 3, 4],
        "bust": True,
        "lost": 150,
    }
    assert (g.turn, g.pot, g.hand, g.dice, g.scores) == (1, 0, 5, None, [0, 0])
    assert g.throw([2, 2, 3, 4, 6])["lost"] == 0 and g.turn == 0


def test_a_seat_gets_on_the_board_with_500_from_one_turn():
    g = thrown("15233")
    with pytest.raises(
        ValueError,
        match="north isn't on the board: 500 in one turn gets on, and this is 150",
    ):
        g.bank([1, 5])
    assert g.dice == [1, 5, 2, 3, 3] and not g.on_board[0]
    g = thrown("55533")
    assert g.bank([5, 5, 5]) == {
        "seat": "north",
        "aside": [5, 5, 5],
        "points": 500,
        "pot": 500,
        "score": 500,
    }
    assert g.on_board == [True, False] and g.turn == 1 and g.hand == 5 and g.pot == 0


def test_500_counts_what_the_turn_already_made():
    g = thrown("44423")
    g.keep([4, 4, 4])
    g.throw([1, 6])
    assert g.bank([1])["pot"] == 500


def test_a_seat_on_the_board_keeps_any_points():
    g = thrown("55533", seats=1)
    g.bank([5, 5, 5])
    g.throw([5, 2, 2, 3, 4])
    assert g.bank([5]) == {
        "seat": "north",
        "aside": [5],
        "points": 50,
        "pot": 50,
        "score": 550,
    }


def test_the_turn_goes_round_the_seats():
    g = tt.Game(3)
    seen = []
    for _ in range(4):
        seen.append(tt.SEATS[g.turn])
        g.throw([1, 1, 1, 2, 2])
        g.bank([1, 1, 1])
    assert seen == ["north", "east", "south", "north"] and g.scores == [
        2000,
        1000,
        1000,
    ]


def test_the_first_seat_to_10000_wins_and_the_game_stops_there():
    g = tt.Game(3)
    for _ in range(9):
        for _ in range(3):
            g.throw([1, 1, 1, 1, 2])
            g.bank([1, 1, 1, 1])
    assert g.scores == [9900, 9900, 9900] and not g.over and g.result() == "on"
    g.throw([1, 2, 2, 3, 3])
    assert g.bank([1])["score"] == 10000
    assert g.over and g.turn == 0 and g.result() == "north won, 10000 to 9900, 9900"
    for doing in (g.wanted, lambda: g.keep([1]), lambda: g.bank([1])):
        with pytest.raises(ValueError, match="the game is over"):
            doing()


def test_just_short_of_10000_plays_on():
    g = tt.Game(1)
    for _ in range(9):
        g.throw([1, 1, 1, 1, 2])
        g.bank([1, 1, 1, 1])
    g.throw([5, 2, 2, 3, 3])
    g.bank([5])
    assert g.scores == [9950] and not g.over
    g.throw([5, 2, 2, 3, 3])
    g.bank([5])
    assert g.over and g.result() == "north won, 10000"


def test_a_game_seats_two_unless_told():
    g = tt.Game()
    assert g.seats == 2 and g.scores == [0, 0] and g.on_board == [False, False]


@pytest.mark.parametrize("seats", [0, 5, None, "2", True])
def test_a_game_seats_one_to_four(seats):
    with pytest.raises(ValueError, match="a game seats 1 to 4"):
        tt.Game(seats)


def test_a_thousand_games_thrown_at_random_end_as_the_rules_say():
    """Seats that set aside the most and stop at 300 once on the board: every
    game ends with one seat at 10,000 or more, the others under it, and no
    seat ever holding points it didn't get on the board with."""
    rng = random.Random(10000)
    for _ in range(1000):
        g = tt.Game(rng.randint(1, 4))
        for _ in range(100_000):
            said = g.throw([rng.randint(1, 6) for _ in range(g.hand)])
            while not said["bust"]:
                take = tt.best(g.dice)
                want = 500 if not g.on_board[g.turn] else 300
                if g.pot + tt.points(take) >= want:
                    g.bank(take)
                    break
                g.keep(take)
                said = g.throw([rng.randint(1, 6) for _ in range(g.hand)])
            assert all(s == 0 or on for s, on in zip(g.scores, g.on_board))
            if g.over:
                break
        top = max(g.scores)
        assert (
            g.over and top >= tt.TARGET and sum(s >= tt.TARGET for s in g.scores) == 1
        )
        assert g.result().startswith(f"{tt.SEATS[g.scores.index(top)]} won, {top}")


# ── on the record ────────────────────────────────────────────────────────────
def play(t: Table, stop_at: int = 300, turns: int = 10_000) -> None:
    """Play the game on the table from the command line the way the random
    seats do, until it is over or as many times as said."""
    for _ in range(turns):
        g = t.game()
        if g.over:
            return
        take = tt.best(g.dice)
        want = 500 if not g.on_board[g.turn] else stop_at
        verb = "bank" if g.pot + tt.points(take) >= want else "keep"
        assert tt.main(["--box", str(t.box), verb, *map(str, take), *NOW]) == 0


def test_new_throws_five_as_dices_own_row(t):
    got = t.run("new")
    assert got.returncode == 0 and got.stdout.startswith("new game at row 1, 2 seats\n")
    rows = t.rows()
    op, roll, throw = rows[1:4]
    assert (op["kind"], op["seats"], op["dice"], op["target"], op["on_board"]) == (
        tt.OPEN,
        2,
        5,
        10000,
        500,
    )
    assert (roll["kind"], roll["dice"], roll["generator"]) == (
        "roll",
        "5d6",
        "sha256-stream/v1",
    )
    assert throw["kind"] == tt.THROW and throw["roll"] == roll["n"] == throw["n"] - 1
    assert (
        throw["dice"] == tt.faces_of(roll)
        and throw["seat"] == "north"
        and throw["game"] == op["n"]
    )
    g = t.game()
    assert g.dice is not None and rows[-1]["bust"] is False
    assert f"{tt.SEATS[g.turn]}: {' '.join(map(str, g.dice))}   (0 this turn, not on the board (500 in one turn gets on); keep or bank)" in got.stdout  # fmt: skip


def test_new_seats_as_many_as_asked(t):
    assert "3 seats" in t.run("new", "3").stdout and t.rows()[1]["seats"] == 3


def test_one_seat_is_said_as_one(t):
    assert "new game at row 1, 1 seat\n" in t.run("new", "1").stdout


def test_keep_writes_what_was_set_aside_and_throws_the_rest(t):
    t.run("new")
    g = t.game()
    seat, take = tt.SEATS[g.turn], one(g.dice)
    left = len(g.dice) - len(take)
    got = t.run("keep", *map(str, take))
    rows = t.rows()
    keep = next(r for r in rows if r["kind"] == tt.KEEP)
    roll, throw = rows[keep["n"] + 1], rows[keep["n"] + 2]
    assert got.returncode == 0
    assert (keep["seat"], keep["aside"], keep["points"], keep["pot"], keep["hand"]) == (seat, take, tt.points(take), tt.points(take), left)  # fmt: skip
    assert (
        roll["dice"] == f"{left}d6"
        and throw["kind"] == tt.THROW
        and throw["roll"] == roll["n"]
    )
    assert got.stdout.startswith(f"{seat} sets aside {' '.join(map(str, take))} for {keep['points']}, {keep['pot']} this turn, and throws {left}   (row {keep['n']})\n")  # fmt: skip


def test_a_game_played_from_the_command_line_holds_and_shows_how_it_stands(t):
    t.run("new", "2")
    play(t, turns=40)
    rows = t.rows()
    g = t.game()
    banks = [r for r in rows if r["kind"] == tt.BANK]
    busts = [r for r in rows if r["kind"] == tt.THROW and r["bust"]]
    assert banks and busts and all(r["result"] == "on" for r in banks)
    assert sum(r["pot"] for r in banks if r["seat"] == "north") == g.scores[0]
    assert all(b["roll"] == b["n"] - 1 and "lost" in b for b in busts)
    assert t.run("check").stdout == "1 game of 10,000 on the record; every one holds.\n"
    shown = t.run("show").stdout.splitlines()
    assert shown[0].split()[:2] == ["north", str(g.scores[0])] and shown[1].split()[
        :2
    ] == ["east", str(g.scores[1])]
    assert ("not on the board" in shown[0]) == (not g.on_board[0])
    assert shown[-1].startswith(
        f"{tt.SEATS[g.turn]}: {' '.join(map(str, g.dice))}   ({g.pot} this turn"
    )
    assert ("not on the board" in shown[-1]) == (not g.on_board[g.turn])


def test_a_bust_is_told_and_the_next_seat_throws_at_once(t):
    t.run("new", "2")
    out, before = "", 0
    for _ in range(200):
        g = t.game()
        before = len(t.rows())
        out = t.run("keep", *map(str, tt.best(g.dice))).stdout
        if "nothing scores" in out:
            break
    busts = [r for r in t.rows()[before:] if r["kind"] == tt.THROW and r["bust"]]
    assert busts and busts[0]["lost"] > 0 and all(b["lost"] == 0 for b in busts[1:])
    for bust in busts:
        assert f"{bust['seat']} throws {' '.join(map(str, bust['dice']))}: nothing scores, {bust['lost']} lost   (row {bust['n']})" in out  # fmt: skip
    assert out.splitlines()[-1].endswith("keep or bank)")
    assert t.game().dice is not None


def test_bank_alone_sets_aside_everything_that_scores(t):
    t.run("new", "1")
    for _ in range(500):
        g = t.game()
        take = tt.best(g.dice)
        if g.pot + tt.points(take) >= 500:
            break
        t.run("keep", *map(str, take))
    before = t.game()
    got = t.run("bank")
    bank = [r for r in t.rows() if r["kind"] == tt.BANK][-1]
    pot = before.pot + tt.points(take)
    assert (
        got.returncode == 0
        and bank["aside"] == take
        and bank["pot"] == pot == bank["score"]
    )
    assert f"north sets aside {' '.join(map(str, take))} for {bank['points']} and keeps {pot}: {pot} in all   (row {bank['n']})" in got.stdout  # fmt: skip
    assert t.game().on_board == [True]


def test_a_whole_game_played_to_10000_holds_and_stops(t):
    t.run("new", "1")
    play(t, stop_at=1000)
    g = t.game()
    last = t.rows()[-1]
    assert (
        g.over
        and last["kind"] == tt.BANK
        and last["score"] >= 10000
        and last["result"] == f"north won, {last['score']}"
    )
    assert (
        t.run("show").stdout.splitlines()[-1]
        == f"the game is over: north won, {last['score']}"
    )
    assert t.run("check").stdout == "1 game of 10,000 on the record; every one holds.\n"
    for argv in (("keep", "1"), ("bank",)):
        got = t.run(*argv)
        assert got.returncode == 2 and "the game is over" in got.stderr
    assert len(t.rows()) == last["n"] + 1
    assert t.run("new").returncode == 0
    assert (
        t.run("check").stdout == "2 games of 10,000 on the record; every one holds.\n"
    )


def test_what_the_rules_dont_allow_is_refused_and_writes_nothing(t):
    t.run("new")
    g = t.game()
    absent = next(f for f in range(1, 7) if f not in g.dice)
    before = len(t.rows())
    for argv, why in [
        (("keep", str(absent)), "isn't in the throw"),
        (("bank", str(absent)), "isn't in the throw"),
        (("keep", "7"), "the dice set aside are faces, like keep 1 5"),
        (("bank", "15"), "the dice set aside are faces, like bank 1 5"),
        (("new",), "the game opened at row 1 isn't over"),
    ]:
        got = t.run(*argv)
        assert (
            got.returncode == 2
            and why in got.stderr
            and got.stderr.startswith("refused: ")
        ), argv
    assert len(t.rows()) == before


@pytest.mark.parametrize("seats", ["0", "5", "two"])
def test_new_refuses_seats_a_game_doesnt_have(t, seats):
    got = t.run("new", seats)
    assert (
        got.returncode == 2
        and f"{seats} seats: a game seats 1 to 4" in got.stderr
        and len(t.rows()) == 1
    )


@pytest.mark.parametrize("argv", [("show",), ("keep", "1"), ("bank",)])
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


def opened(t) -> tuple[tt.Game, int, dict]:
    """A new game, and what its seat would truly say setting one die aside."""
    t.run("new")
    g = t.game()
    take = one(g.dice)
    said = {
        "seat": tt.SEATS[g.turn],
        "aside": take,
        "points": tt.points(take),
        "pot": tt.points(take),
        "hand": len(g.dice) - len(take),
    }
    return g, len(t.rows()), said


@pytest.mark.parametrize(
    "field,value", [("points", 5000), ("pot", 5000), ("hand", 5), ("aside", [])]
)
def test_check_finds_a_keep_that_says_what_the_dice_dont_give(t, field, value):
    _, n, said = opened(t)
    t.forge(tt.KEEP, game=t.game_n(), **{**said, field: value})
    refused(t, f"row {n} (game 1): ")
    assert (
        "the dice give" in t.run("check").stderr
        or "set aside at least one die" in t.run("check").stderr
    )


def test_check_finds_a_row_out_of_turn(t):
    g, n, said = opened(t)
    other = tt.SEATS[(g.turn + 1) % 2]
    t.forge(tt.KEEP, game=t.game_n(), **{**said, "seat": other})
    refused(t, f"row {n} (game 1): it is {tt.SEATS[g.turn]}'s turn")


def test_check_finds_dice_set_aside_that_werent_thrown(t):
    g, n, said = opened(t)
    absent = next(f for f in range(1, 7) if f not in g.dice)
    t.forge(tt.KEEP, game=t.game_n(), **{**said, "aside": [absent]})
    refused(t, f"row {n} (game 1): {absent} isn't in the throw")


def test_check_finds_a_row_that_doesnt_say_what_it_set_aside(t):
    _, n, said = opened(t)
    said.pop("aside")
    t.forge(tt.KEEP, game=t.game_n(), **said)
    refused(t, f"row {n} (game 1): it says the dice set aside, a list")


def test_check_finds_a_seat_kept_onto_the_board_with_too_little(t):
    g, n, said = opened(t)
    if said["points"] >= 500:
        pytest.skip("this seed threw 500 at once")
    t.forge(tt.BANK, game=t.game_n(), seat=said["seat"], aside=said["aside"], points=said["points"], pot=said["points"], score=said["points"], result="on")  # fmt: skip
    refused(t, f"row {n} (game 1): {said['seat']} isn't on the board")


@pytest.mark.parametrize(
    "field,value",
    [("score", 9999), ("result", "north won, 500"), ("points", 1), ("pot", 1)],
)
def test_check_finds_a_bank_that_says_what_didnt_happen(t, field, value):
    t.run("new", "1")
    for _ in range(500):
        g = t.game()
        take = tt.best(g.dice)
        if g.pot + tt.points(take) >= 500:
            break
        t.run("keep", *map(str, take))
    pot = g.pot + tt.points(take)
    said = {
        "seat": "north",
        "aside": take,
        "points": tt.points(take),
        "pot": pot,
        "score": pot,
        "result": "on",
    }
    n = len(t.rows())
    t.forge(tt.BANK, game=t.game_n(), **{**said, field: value})
    refused(
        t,
        f"row {n} (game 1): the dice give {tt.points(take)}, {pot} this turn, {pot} in all, on",
    )


def test_check_finds_a_throw_while_one_is_on_the_table(t):
    _, n, _ = opened(t)
    roll = t.roll(["roll", "5d6"])
    t.forge(
        tt.THROW,
        game=t.game_n(),
        seat=t.rows()[n - 1]["seat"],
        roll=roll["n"],
        dice=tt.faces_of(roll),
        bust=False,
    )
    refused(t, f"row {n + 1} (game 1): ")
    assert "has a throw on the table: keep or bank" in t.run("check").stderr


def kept_one(t) -> tuple[int, str, int]:
    """A new game with one die set aside by hand, no throw after it: the row
    it is at, the seat, and how many dice are left to throw."""
    g, n, said = opened(t)
    t.forge(tt.KEEP, game=t.game_n(), **said)
    return n + 1, said["seat"], said["hand"]


def test_check_finds_a_throw_with_no_dice_row_straight_before_it(t):
    n, seat, hand = kept_one(t)
    t.forge(
        tt.THROW, game=t.game_n(), seat=seat, roll=n - 1, dice=[1] * hand, bust=False
    )
    refused(t, f"row {n} (game 1): its dice aren't a {hand}d6 throw straight before it")


def test_check_finds_a_throw_of_the_wrong_number_of_dice(t):
    n, seat, hand = kept_one(t)
    roll = t.roll(["roll", "5d6"])
    t.forge(
        tt.THROW,
        game=t.game_n(),
        seat=seat,
        roll=roll["n"],
        dice=tt.faces_of(roll),
        bust=False,
    )
    refused(
        t, f"row {n + 1} (game 1): its dice aren't a {hand}d6 throw straight before it"
    )


def test_check_finds_dice_that_arent_what_was_thrown(t):
    n, seat, hand = kept_one(t)
    roll = t.roll(["roll", f"{hand}d6"])
    faces = tt.faces_of(roll)
    t.forge(
        tt.THROW,
        game=t.game_n(),
        seat=seat,
        roll=roll["n"],
        dice=[f % 6 + 1 for f in faces],
        bust=not tt.best(faces),
    )
    refused(t, f"row {n + 1} (game 1): the dice are {' '.join(map(str, faces))}")


def test_check_finds_a_throw_called_a_bust_that_isnt_or_the_other_way(t):
    n, seat, hand = kept_one(t)
    roll = t.roll(["roll", f"{hand}d6"])
    faces = tt.faces_of(roll)
    bust = not tt.best(faces)
    t.forge(
        tt.THROW,
        game=t.game_n(),
        seat=seat,
        roll=roll["n"],
        dice=faces,
        bust=not bust,
        **({} if bust else {"lost": 0}),
    )
    refused(t, f"row {n + 1} (game 1): the dice are {' '.join(map(str, faces))}")
    assert ("nothing scores and" in t.run("check").stderr) == bust


def test_check_finds_said_dice_in_a_game_thrown_on_the_record(t):
    n, seat, hand = kept_one(t)
    roll = t.roll(["said", f"{hand}d6", ",".join("1" * hand)])
    t.forge(
        tt.THROW,
        game=t.game_n(),
        seat=seat,
        roll=roll["n"],
        dice=[1] * hand,
        bust=False,
    )
    refused(
        t,
        f"row {n + 1} (game 1): its dice were said at the table, and this game's are thrown on the record",
    )


def test_check_finds_dice_thrown_on_the_record_in_a_game_of_the_tables_own(t):
    t.run("new", "--said")
    roll = t.roll(["roll", "5d6"])
    faces = tt.faces_of(roll)
    t.forge(
        tt.THROW,
        game=t.game_n(),
        seat="north",
        roll=roll["n"],
        dice=faces,
        bust=not tt.best(faces),
    )
    refused(
        t,
        "row 3 (game 1): its dice were thrown on the record, and this game's are said at the table",
    )


def test_a_roll_said_beside_the_games_is_dices_own_business(t):
    t.run("new")
    t.roll(["said", "5d6", "1,1,1,1,1"])
    assert t.run("check").returncode == 0


def test_check_finds_a_game_that_doesnt_say_whose_dice_it_plays_with(t):
    t.forge(tt.OPEN, seats=2, throws="paper")
    refused(
        t,
        "row 1: a game's dice are the record's, said at the table, or written a turn at a time",
    )


def test_a_game_opened_without_saying_is_thrown_on_the_record(t):
    t.forge(tt.OPEN, seats=1)
    assert t.run("check").returncode == 0 and t.game().table is False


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
    assert got.stdout == (
        "new game at row 1, 3 seats, the table's own dice\n"
        "north to throw 5: roll --said F,F,F,F,F   (0 this turn, not on the board (500 in one turn gets on))\n"
    )
    assert (
        t.run("show")
        .stdout.splitlines()[-1]
        .startswith("north to throw 5: roll --said F,F,F,F,F")
    )


def test_a_game_thrown_on_the_record_says_so_in_its_first_row(t):
    t.run("new")
    assert t.rows()[1]["throws"] == "record"


def test_dice_said_are_kept_as_said_and_played_like_any(t):
    t.run("new", "--said")
    got = t.run("roll", "--said", "1,1,1,5,2")
    roll, throw = t.rows()[-2:]
    assert (
        got.returncode == 0
        and (roll["kind"], roll["dice"], roll["generator"]) == ("roll", "5d6", "said")
        and "seed" not in roll
    )
    assert (throw["dice"], throw["roll"], throw["bust"], throw["seat"]) == (
        [1, 1, 1, 5, 2],
        roll["n"],
        False,
        "north",
    )
    assert (
        got.stdout
        == "north: 1 1 1 5 2   (0 this turn, not on the board (500 in one turn gets on); keep or bank)\n"
    )
    got = t.run("keep", "1", "1", "1", "5")
    assert len(t.rows()) == 5 and got.stdout.splitlines()[-1] == "north to throw 1: roll --said F   (1050 this turn, not on the board (500 in one turn gets on))"  # fmt: skip
    got = t.run("roll", "--said", "3")
    assert (
        t.rows()[-1]["bust"] is True
        and t.rows()[-1]["lost"] == 1050
        and t.rows()[-2]["dice"] == "1d6"
    )
    assert got.stdout == (
        "north throws 3: nothing scores, 1050 lost   (row 6)\n"
        "east to throw 5: roll --said F,F,F,F,F   (0 this turn, not on the board (500 in one turn gets on))\n"
    )
    t.run("roll", "--said", "5,5,5,2,3")
    got = t.run("bank")
    assert "east sets aside 5 5 5 for 500 and keeps 500: 500 in all" in got.stdout
    assert (
        got.stdout.splitlines()[-1].startswith("north to throw 5:")
        and t.rows()[-1]["kind"] == tt.BANK
    )
    assert t.run("check").stdout == "1 game of 10,000 on the record; every one holds.\n"


def test_a_seat_on_the_board_is_no_longer_told_how_to_get_on(t):
    t.run("new", "1", "--said")
    t.run("roll", "--said", "5,5,5,2,3")
    assert (
        t.run("bank").stdout.splitlines()[-1]
        == "north to throw 5: roll --said F,F,F,F,F   (0 this turn)"
    )


def test_a_whole_game_of_the_tables_own_dice_holds_and_stops_at_10000(t):
    t.run("new", "1", "--said")
    for _ in range(9):
        assert tt.main(["--box", str(t.box), "roll", "--said", "1,1,1,1,2", *NOW]) == 0
        assert tt.main(["--box", str(t.box), "bank", *NOW]) == 0
    t.run("roll", "--said", "1,2,2,3,3")
    got = t.run("bank")
    assert (
        got.stdout.splitlines()[-1] == "the game is over: north won, 10000"
        and t.rows()[-1]["result"] == "north won, 10000"
    )
    assert sum(r["kind"] == "roll" and r["generator"] == "said" for r in t.rows()) == 10
    assert t.run("check").stdout == "1 game of 10,000 on the record; every one holds.\n"
    assert "the game is over" in t.run("roll", "--said", "1,1,1,1,1").stderr


def test_a_table_says_its_dice_and_says_as_many_as_it_threw(t):
    t.run("new", "--said")
    for argv, why in [
        (("roll", "--said", "1,5"), "the throw is 5d6: say 5 faces"),
        (("keep", "1"), "no throw is on the table"),
        (("bank",), "no throw is on the table"),
    ]:
        got = t.run(*argv)
        assert got.returncode == 2 and why in got.stderr, argv
    assert len(t.rows()) == 2
    t.run("roll", "--said", "1,5,2,3,3")
    got = t.run("roll", "--said", "1,1,1,1,1")
    assert (
        got.returncode == 2
        and "north has a throw on the table: keep or bank" in got.stderr
    )
    t.run("keep", "1", "5")
    got = t.run("roll", "--said", "1,1")
    assert (
        got.returncode == 2
        and "the throw is 3d6: say 3 faces" in got.stderr
        and len(t.rows()) == 5
    )


def test_a_game_thrown_on_the_record_takes_no_said_dice(t):
    t.run("new")
    g = t.game()
    t.run("keep", *map(str, one(g.dice)))
    while (
        t.game().dice is not None
    ):  # thrown at once; set one aside by hand so a throw is due
        g = t.game()
        t.forge(tt.KEEP, game=t.game_n(), seat=tt.SEATS[g.turn], aside=one(g.dice), points=tt.points(one(g.dice)), pot=g.pot + tt.points(one(g.dice)), hand=(len(g.dice) - len(one(g.dice))) or 5)  # fmt: skip
    before = len(t.rows())
    got = t.run("roll", "--said", ",".join("1" * t.game().hand))
    assert (
        got.returncode == 2
        and "this game's dice are thrown on the record, not said" in got.stderr
    )
    assert len(t.rows()) == before


@pytest.mark.parametrize("argv", [("roll",), ("roll", "--said"), ("roll", "1", "--said", "1,1"), ("roll", "--said", "7,1,1,1,1"), ("roll", "--said", "1 2 3"), ("new", "--said", "1,2"), ("show", "--said"), ("check", "--said"), ("keep", "1", "--said"), ("bank", "--said", "1,5")])  # fmt: skip
def test_said_is_faces_with_commas_and_only_where_dice_are_thrown(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("play_ten_thousand.py --box DIR") == 7
        and len(t.rows()) == 1
    )


def test_check_finds_a_row_whose_game_was_never_opened(t):
    t.forge(tt.KEEP, game=0, seat="north", aside=[1], points=100, pot=100, hand=4)
    refused(t, "row 1: its game isn't a game opened before it")


def test_check_finds_a_game_opened_for_seats_it_cant_have(t):
    t.forge(tt.OPEN, seats=9)
    refused(t, "row 1: a game seats 1 to 4")


def test_check_on_a_record_with_no_games_holds(t):
    assert (
        t.run("check").stdout == "0 games of 10,000 on the record; every one holds.\n"
    )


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
    g.keep(one(g.dice))
    fake = tmp_path / "dice.py"
    fake.write_text(body)
    monkeypatch.setattr(tt, "DICE", fake)
    before = len(t.rows())
    with pytest.raises(RuntimeError, match=f"dice refused the throw: {said}"):
        tt.throw_dice(t.box, t.game_n(), g, NOW[1])
    assert len(t.rows()) == before


# ── written a turn at a time ─────────────────────────────────────────────────
def test_a_turn_written_adds_its_points_and_passes_the_turn():
    g = tt.Game(2, "written")
    assert g.write(650) == {"seat": "north", "points": 650, "score": 650}
    assert (g.turn, g.scores, g.on_board) == (1, [650, 0], [True, False])
    assert g.write(0) == {"seat": "east", "points": 0, "score": 0}
    assert (g.turn, g.scores, g.on_board) == (0, [650, 0], [True, False])
    assert g.write(50)["score"] == 700


@pytest.mark.parametrize("points,why", [(125, "125 isn't a turn's points: they come in 50s"), (-50, "-50 isn't a turn's points"), ("650", "650 isn't a turn's points"), (True, "True isn't a turn's points"), (None, "None isn't a turn's points"), (450, "north isn't on the board: 500 in one turn gets on, so 450 is written 0"), (50, "so 50 is written 0")])  # fmt: skip
def test_points_that_arent_a_turns_arent_written(points, why):
    g = tt.Game(2, "written")
    with pytest.raises(ValueError, match=why):
        g.write(points)
    assert g.scores == [0, 0] and g.turn == 0 and not g.on_board[0]


def test_500_exactly_gets_on_the_board_and_a_turn_of_nothing_doesnt():
    g = tt.Game(1, "written")
    g.write(0)
    assert g.on_board == [False]
    g.write(500)
    assert g.on_board == [True] and g.scores == [500]
    g.write(0)
    assert g.on_board == [True] and g.scores == [500]


def test_a_written_game_stops_at_10000():
    g = tt.Game(2, "written")
    for _ in range(4):
        g.write(2400)
        g.write(2450)
    g.write(350)
    assert g.scores == [9950, 9800] and not g.over
    g.write(200)
    assert g.over and g.turn == 1 and g.result() == "east won, 10000 to 9950"
    with pytest.raises(ValueError, match="the game is over"):
        g.write(50)


def test_a_game_is_written_or_thrown_and_not_both():
    g = tt.Game(1, "written")
    for doing in (
        g.wanted,
        lambda: g.throw([1, 2, 3, 4, 5]),
        lambda: g.keep([1]),
        lambda: g.bank([1]),
    ):
        with pytest.raises(
            ValueError, match="this game is written a turn at a time: write POINTS"
        ):
            doing()
    for how in ("record", "said"):
        with pytest.raises(
            ValueError, match="this game's dice are on the record: keep or bank"
        ):
            tt.Game(1, how).write(650)
    with pytest.raises(
        ValueError,
        match="a game's dice are the record's, said at the table, or written",
    ):
        tt.Game(1, "paper")
    assert (tt.Game().how, tt.Game(1, "said").table, tt.Game(1, "written").written, tt.Game().written, tt.Game().table) == ("record", True, True, False, False)  # fmt: skip


def test_new_written_opens_a_game_and_throws_nothing(t):
    got = t.run("new", "3", "--written")
    assert (
        got.returncode == 0
        and len(t.rows()) == 2
        and t.rows()[1]["throws"] == "written"
    )
    assert got.stdout == (
        "new game at row 1, 3 seats, written a turn at a time\n"
        "north to write: write POINTS   (0 for a turn that made nothing, not on the board (500 in one turn gets on))\n"
    )


def test_write_keeps_the_turn_as_one_row(t):
    t.run("new", "--written")
    got = t.run("write", "650")
    row = t.rows()[-1]
    assert got.returncode == 0 and len(t.rows()) == 3
    assert {k: row[k] for k in ("kind", "seat", "points", "score", "result", "game")} == {"kind": tt.WRITE, "seat": "north", "points": 650, "score": 650, "result": "on", "game": 1}  # fmt: skip
    assert got.stdout == (
        "north keeps 650: 650 in all   (row 2)\n"
        "east to write: write POINTS   (0 for a turn that made nothing, not on the board (500 in one turn gets on))\n"
    )
    got = t.run("write", "0")
    assert (
        got.stdout
        == "east keeps nothing: 0 in all   (row 3)\nnorth to write: write POINTS   (0 for a turn that made nothing)\n"
    )
    shown = t.run("show").stdout.splitlines()
    assert shown[0].split() == ["north", "650"] and shown[1].split() == [
        "east",
        "0",
        "not",
        "on",
        "the",
        "board",
    ]


def test_a_whole_game_written_holds_and_stops_at_10000(t):
    t.run("new", "2", "--written")
    for _ in range(9):
        assert tt.main(["--box", str(t.box), "write", "1100", *NOW]) == 0
        assert tt.main(["--box", str(t.box), "write", "0", *NOW]) == 0
    got = t.run("write", "100")
    assert (
        got.stdout
        == "north keeps 100: 10000 in all   (row 20)\nthe game is over: north won, 10000 to 0\n"
    )
    assert t.rows()[-1]["result"] == "north won, 10000 to 0" and not any(
        r["kind"] == "roll" for r in t.rows()
    )
    assert t.run("check").stdout == "1 game of 10,000 on the record; every one holds.\n"
    assert "the game is over" in t.run("write", "50").stderr


def test_what_a_written_game_doesnt_allow_is_refused_and_writes_nothing(t):
    t.run("new", "--written")
    for argv, why in [
        (
            ("write", "125"),
            "125 isn't a turn's points: they come in 50s, and 0 is a turn that made nothing",
        ),
        (("write", "lots"), "lots isn't a turn's points"),
        (
            ("write", "350"),
            "north isn't on the board: 500 in one turn gets on, so 350 is written 0",
        ),
        (("keep", "1"), "this game is written a turn at a time: write POINTS"),
        (("bank",), "this game is written a turn at a time"),
        (("roll", "--said", "1,2,3,4,5"), "this game is written a turn at a time"),
    ]:
        got = t.run(*argv)
        assert got.returncode == 2 and why in got.stderr, argv
    assert len(t.rows()) == 2


def test_a_game_on_the_record_takes_no_written_turn(t):
    t.run("new")
    before = len(t.rows())
    got = t.run("write", "650")
    assert (
        got.returncode == 2
        and "this game's dice are on the record: keep or bank" in got.stderr
        and len(t.rows()) == before
    )


def test_write_is_refused_before_a_game_is_opened(t):
    assert "no game is open: start one with new" in t.run("write", "650").stderr


@pytest.mark.parametrize(
    "field,value",
    [
        ("points", 125),
        ("points", 450),
        ("score", 9999),
        ("result", "north won, 650"),
        ("seat", "east"),
    ],
)
def test_check_finds_a_written_turn_that_doesnt_hold(t, field, value):
    t.run("new", "--written")
    said = {"seat": "north", "points": 650, "score": 650, "result": "on"}
    t.forge(tt.WRITE, game=t.game_n(), **{**said, field: value})
    refused(t, "row 2 (game 1): ")


def test_check_says_what_a_written_turn_makes(t):
    t.run("new", "--written")
    t.forge(tt.WRITE, game=t.game_n(), seat="north", points=650, score=700, result="on")
    refused(t, "row 2 (game 1): that makes 650 in all, on")


def test_check_finds_a_written_turn_in_a_game_on_the_record(t):
    t.run("new")
    n = len(t.rows())
    t.forge(
        tt.WRITE,
        game=t.game_n(),
        seat=tt.SEATS[t.game().turn],
        points=650,
        score=650,
        result="on",
    )
    refused(t, f"row {n} (game 1): this game's dice are on the record: keep or bank")


@pytest.mark.parametrize("argv", [("new", "--said", "--written"), ("write",), ("write", "650", "50"), ("write", "650", "--written"), ("show", "--written"), ("keep", "1", "--written"), ("write", "650", "--said", "1,2")])  # fmt: skip
def test_written_is_said_once_when_a_game_is_opened(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("play_ten_thousand.py --box DIR") == 7
        and len(t.rows()) == 1
    )


# ── the command line ─────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "argv",
    [(), ("deal",), ("show", "x"), ("check", "x"), ("new", "2", "3"), ("keep",), ("keep", "1", "1", "1", "1", "1", "1"), ("bank", "1", "1", "1", "1", "1", "1")],
)  # fmt: skip
def test_a_command_line_that_isnt_one_is_refused(t, argv):
    got = t.run(*argv)
    assert (
        got.returncode == 2
        and got.stderr.count("play_ten_thousand.py --box DIR") == 7
        and got.stdout == ""
    )


def test_no_box_named_is_refused_and_names_the_script():
    got = subprocess.run(
        [sys.executable, str(HERE / "play_ten_thousand.py")],
        capture_output=True,
        text=True,
    )
    assert got.returncode == 2 and "play_ten_thousand.py" in got.stderr


def test_a_folder_that_isnt_a_box_is_refused(tmp_path):
    got = subprocess.run([sys.executable, str(HERE / "play_ten_thousand.py"), "--box", str(tmp_path), "new"], capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 2 and "not a kernel box; init first" in got.stderr


def test_a_record_that_doesnt_verify_is_refused(t):
    t.run("new")
    rec = t.box / "record.jsonl"
    rec.write_text(rec.read_text().replace('"seats":2', '"seats":3'))
    got = t.run("show")
    assert got.returncode == 2 and "the record doesn't verify" in got.stderr
