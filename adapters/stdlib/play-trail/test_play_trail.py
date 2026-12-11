"""trail: the road drawn from the bot's stream, every day told and every game
played again by check."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("play-trail", HERE / "play_trail.py")
tm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tm)
NOW = ["--now", "2026-11-01T09:00:00Z"]
KIT = "buy/oxen=4+food=900+ammo=100+parts=3+medicine=3"


def make(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "a.txt").write_text("x\n")
    b = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(b), "--pile", str(pile), "--key", str(tmp_path / "k"), *NOW],
                   check=True, capture_output=True)  # fmt: skip
    return b


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "play_trail.py"), *argv],
        capture_output=True,
        text=True,
    )


def last(b: Path) -> dict:
    return json.loads((b / "record.jsonl").read_text().splitlines()[-1])


class Fake:
    """A stream that answers from a list, then with the largest draw it can
    (so nothing happens); pick takes the item at `at`."""

    def __init__(self, *draws, at=0):
        self.draws, self.at, self.asked = list(draws), at, []

    def below(self, k):
        self.asked.append(k)
        return self.draws.pop(0) if self.draws else k - 1

    def pick(self, items):
        return items[self.at]


def fresh(**over):
    st, _ = tm.start(tm.seed_of("fresh"))
    st.update(oxen=4, food=1000, ammo=50, parts=1, medicine=0, cash=50000)
    st.update(over)
    return st


def one_day(st, rng, pace="steady", ration="filling", travel=True):
    told: list[str] = []
    miles = tm.day(st, rng, told, pace, ration, travel)
    return miles, told


def test_dates_and_money_are_said_the_way_a_person_says_them():
    assert [tm.date(d) for d in (0, 30, 31, 60, 61, 62, 274, 275, 305)] == [
        "March 1", "March 31", "April 1", "April 30", "May 1", "May 2", "November 30",
        "December 1", "December 31",
    ]  # fmt: skip
    assert tm.money(80000) == "$800.00" and tm.money(5) == "$0.05"
    assert tm.money(2000) == "$20.00" and tm.money(125) == "$1.25"


def test_the_party_is_five_names_drawn_from_the_seed():
    st, _ = tm.start(tm.seed_of("a"))
    names = [p["name"] for p in st["people"]]
    assert len(set(names)) == 5 and set(names) <= set(tm.NAMES)
    assert st["people"] == tm.start(tm.seed_of("a"))[0]["people"]
    assert any(tm.start(tm.seed_of(t))[0]["people"] != st["people"] for t in "bcdef")
    assert all(p["alive"] and not p["ill"] for p in st["people"])
    assert (st["day"], st["miles"], st["cash"], st["status"]) == (0, 0, 80000, "open")
    assert [m for m, _, k in tm.LANDMARKS if k == "river"] == [102, 185, 1395]
    assert tm.LANDMARKS[-1][:2] == (2000, "the Willamette Valley")
    assert tm.STORES == {0, 304, 640, 989, 1224, 1534}
    assert [m for m, _, _ in tm.LANDMARKS] == sorted(m for m, _, _ in tm.LANDMARKS)


def test_a_quiet_day_eats_by_the_ration_and_makes_miles_by_oxen_and_pace():
    for ration, lb in (("filling", 15), ("meager", 10), ("bare", 5)):
        st = fresh()
        miles, told = one_day(st, Fake(), ration=ration)
        assert (miles, told) == (12, []) and st["food"] == 1000 - lb and st["day"] == 1
    for pace, mi in (("steady", 12), ("strenuous", 15), ("grueling", 19)):
        assert one_day(fresh(), Fake(), pace=pace)[0] == mi
    assert one_day(fresh(oxen=2), Fake())[0] == 6
    assert one_day(fresh(oxen=5), Fake())[0] == 15
    assert one_day(fresh(oxen=9), Fake())[0] == 15  # the wagon can't use more
    miles, _ = one_day(fresh(), Fake(), travel=False)
    assert miles == 0  # resting makes none, whatever the oxen
    st = fresh()
    st["people"][4].update(alive=False)
    one_day(st, Fake())
    assert st["food"] == 1000 - 12  # the dead eat nothing


def test_too_little_food_leaves_none_and_fifteen_times_in_a_hundred_someone_starves():
    st = fresh(food=4)
    _, told = one_day(st, Fake(14, at=2))  # the draw: starve below 15
    assert st["food"] == 0 and told[0] == "There is not enough to eat."
    n = st["people"][2]["name"]
    assert told[1] == f"{n} starves." and not st["people"][2]["alive"]
    assert st["status"] == "open"
    st = fresh(food=4)
    _, told = one_day(st, Fake(15))
    assert told == ["There is not enough to eat."] and all(
        p["alive"] for p in st["people"]
    )
    st = fresh(food=15)
    _, told = one_day(st, Fake())
    assert st["food"] == 0 and told == []  # exactly enough is enough
    st = fresh(food=4)
    _, told = one_day(st, Fake(0))  # the leader is picked
    assert (
        st["status"] == "lost"
        and told[-1] == "The leader is dead; the party turns back."
    )


def test_sickness_comes_at_a_chance_the_pace_and_rations_raise():
    for pace, ration, edge in (("steady", "filling", 8), ("strenuous", "filling", 14),
                               ("grueling", "filling", 20), ("steady", "meager", 16),
                               ("steady", "bare", 24), ("grueling", "bare", 36)):  # fmt: skip
        st = fresh()
        _, told = one_day(st, Fake(edge - 1, edge, edge, edge, edge), pace, ration)
        who = st["people"][0]["name"]
        assert told == [f"{who} falls ill."], (pace, ration)
        assert [p["ill"] for p in st["people"]] == [True, False, False, False, False]


def test_an_ill_person_is_cured_by_medicine_or_may_die_or_mend():
    name = lambda st: st["people"][1]["name"]  # noqa: E731
    st = fresh(medicine=2)
    st["people"][1]["ill"] = True
    _, told = one_day(st, Fake(999, 79), "steady", "filling", False)
    assert told == [f"Medicine cures {name(st)}."]
    assert not st["people"][1]["ill"] and st["medicine"] == 1
    st = fresh(medicine=2)  # it's four times in five: the fifth is spent for nothing
    st["people"][1]["ill"] = True
    _, told = one_day(st, Fake(999, 80), "steady", "filling", False)
    assert told == [f"Medicine doesn't take hold in {name(st)}."]
    assert st["people"][1]["ill"] and st["medicine"] == 1
    for ration, edge in (("filling", 5), ("meager", 5), ("bare", 9)):
        for r, what in (
            (edge - 1, "dies"),
            (edge, "mends"),
            (19, "mends"),
            (20, "stays"),
        ):
            st = fresh()
            st["people"][1]["ill"] = True
            # the well draw the thousand, the ill one the hundred, in order
            _, told = one_day(st, Fake(999, r, 999, 999, 999), "steady", ration, False)
            p = st["people"][1]
            if what == "dies":
                assert not p["alive"] and told == [f"{p['name']} dies of the fever."]
            elif what == "mends":
                assert p["alive"] and not p["ill"]
                assert told == [f"{p['name']} is well again."]
            else:
                assert p["alive"] and p["ill"] and told == []
    st = fresh()
    st["people"][1]["ill"] = True
    _, told = one_day(st, Fake(999, 0))
    assert not st["people"][1]["alive"] and st["status"] == "open"


def test_the_whole_party_dying_ends_it_and_so_does_the_leader():
    st = fresh()
    for p in st["people"][1:]:
        p["alive"] = False
    st["people"][0]["ill"] = True
    _, told = one_day(st, Fake(0))
    assert (
        st["status"] == "lost"
        and told[-1] == "The leader is dead; the party turns back."
    )
    st = fresh()
    st["people"][0].update(alive=False)
    for p in st["people"][2:]:
        p["alive"] = False
    st["people"][1]["ill"] = True
    _, told = one_day(st, Fake(0))
    assert st["status"] == "lost" and told[-1] == "Nobody is left."


def test_the_road_breaks_wheels_kills_oxen_storms_and_thieves():
    st = fresh()
    miles, told = one_day(st, Fake(*[999] * 5, 2))  # a wheel, 2 below 3
    assert (
        told == ["A wheel breaks; you fit a spare part."]
        and st["parts"] == 0
        and miles == 12
    )
    st = fresh()
    miles, told = one_day(st, Fake(*[999] * 5, 3))
    assert told == [] and st["parts"] == 1
    st = fresh(parts=0)
    miles, told = one_day(st, Fake(*[999] * 5, 2))
    assert (
        told == ["A wheel breaks and you've no spare; the day is lost."] and miles == 0
    )
    st = fresh()
    _, told = one_day(st, Fake(*[999] * 5, 99, 0))
    assert told == ["An ox dies."] and st["oxen"] == 3
    st = fresh()
    _, told = one_day(st, Fake(*[999] * 5, 99, 2))
    assert told == [] and st["oxen"] == 4
    st = fresh(oxen=0)
    _, told = one_day(st, Fake(*[999] * 5, 99, 0))
    assert told == [] and st["oxen"] == 0
    st = fresh()
    miles, told = one_day(st, Fake(*[999] * 5, 99, 99, 7))
    assert told == ["A storm slows the wagon."] and miles == 6
    miles, told = one_day(fresh(), Fake(*[999] * 5, 99, 99, 8))
    assert told == [] and miles == 12
    st = fresh(food=1000)
    _, told = one_day(st, Fake(*[999] * 5, 99, 99, 99, 0))
    assert st["food"] == 985 - 197 and told == [
        "Thieves take 197 lb of food in the night."
    ]
    st = fresh()
    _, told = one_day(st, Fake(*[999] * 5, 99, 99, 99, 1))
    assert told == [] and st["food"] == 985
    st = fresh()
    _, told = one_day(st, Fake(), travel=False)
    assert told == [] and Fake().draws == [] and st["day"] == 1
    # a day that isn't travel draws no road events at all
    f = Fake()
    one_day(fresh(), f, travel=False)
    assert f.asked == [1000] * 5
    f = Fake()
    one_day(fresh(), f)
    assert f.asked == [1000] * 5 + [100, 200, 100, 200]


def test_snow_closes_the_trail_on_the_first_of_december():
    st = fresh(day=273)
    one_day(st, Fake())
    assert st["status"] == "open" and st["day"] == 274
    _, told = one_day(st, Fake())
    assert st["status"] == "lost" and st["day"] == 275
    assert told == ["Snow closes the trail; you winter where you are."]
    st = fresh(day=274)
    st["people"][0]["ill"] = True
    _, told = one_day(st, Fake(0))  # the leader dies the same day: one ending is told
    assert told[-1] == "The leader is dead; the party turns back." and len(told) == 2


def test_a_leg_stops_at_a_river_a_fort_and_the_end_but_not_at_a_sight():
    st = fresh(miles=100)
    told: list[str] = []
    tm.travel(st, Fake(), told, "steady", "filling")
    assert (
        st["miles"] == 102 and st["river"] == 7 and st["next"] == 0 and st["day"] == 1
    )
    assert told == ["You reach the Kansas River. It is 7 feet deep."]
    st = fresh(miles=300, next=2)
    told = []
    tm.travel(st, Fake(), told, "steady", "filling")
    assert (st["miles"], st["next"], st["river"]) == (304, 3, None) and st["day"] == 1
    assert told == ["You reach Fort Kearney. Its store is open."]
    st = fresh(miles=550, next=3)
    told = []
    tm.travel(st, Fake(), told, "steady", "filling")
    assert told[0] == "You pass Chimney Rock." and st["next"] == 5
    assert st["miles"] == 640 and st["day"] == 9  # on to Fort Laramie
    st = fresh(miles=1000, next=8)
    tm.travel(st, Fake(), [], "steady", "filling")
    assert st["miles"] == 1168 and st["day"] == 14  # a leg is fourteen days
    st = fresh(miles=1990, next=12)
    told = []
    tm.travel(st, Fake(), told, "steady", "filling")
    assert st["status"] == "won" and st["miles"] == 2000 and st["next"] == 13
    assert told == [
        "You reach the Willamette Valley on March 2 with 5 of 5 alive. You win!"
    ]
    st = fresh(miles=1990, next=12, day=100)
    st["people"][3]["alive"] = False
    told = []
    tm.travel(st, Fake(), told, "steady", "filling")
    assert told == [
        "You reach the Willamette Valley on June 10 with 4 of 5 alive. You win!"
    ]


def test_a_leg_ends_at_once_on_death_snow_or_the_last_ox():
    st = fresh(oxen=1)
    told: list[str] = []
    tm.travel(st, Fake(*([999] * 5), 99, 0), told, "steady", "filling")
    assert st["oxen"] == 0 and st["day"] == 1 and told == ["An ox dies."]
    st = fresh(day=272)
    tm.travel(st, Fake(), [], "steady", "filling")
    assert st["status"] == "lost" and st["day"] == 275
    try:
        tm.travel(fresh(oxen=0), Fake(), [], "steady", "filling")
    except ValueError as e:
        assert "no oxen" in str(e)
    else:
        raise AssertionError("went on without oxen")


def test_a_river_is_forded_by_its_depth_ferried_or_waited_out():
    def cross(how, depth, draws=(), cash=50000, at=0):
        st = fresh(river=depth, next=0, cash=cash, food=900)
        told: list[str] = []
        tm.cross(st, Fake(*draws, at=at), told, how)
        return st, told

    for depth, edge in ((2, 0), (3, 12), (4, 24), (7, 60)):
        ok, told = cross("ford", depth, [edge])
        assert told == ["You ford the river safely."] and ok["food"] == 900 - 15
        assert ok["river"] is None and ok["next"] == 1 and ok["day"] == 1
        if edge:
            bad, told = cross("ford", depth, [edge - 1, 40])
            assert told == [
                "The wagon is swamped fording the river; 450 lb of food is lost."
            ]
            assert bad["food"] == 450 - 15 and bad["river"] is None and bad["next"] == 1
    bad, told = cross("ford", 7, [0, 39], at=2)
    drowned = bad["people"][2]
    assert (
        told[1] == f"{drowned['name']} is swept away and drowns."
        and not drowned["alive"]
    )
    dry, told = cross("ferry", 7, cash=2000)
    assert dry["cash"] == 0 and told == [
        "You pay $20.00 and the ferry takes you across."
    ]
    assert dry["food"] == 885 and dry["next"] == 1
    try:
        cross("ferry", 7, cash=1999)
    except ValueError as e:
        assert "costs $20.00 and you have $19.99" in str(e)
    else:
        raise AssertionError("ferried on too little cash")
    wait, told = cross("wait", 7, [999] * 5 + [3])
    assert wait["river"] == 5 and wait["next"] == 0 and wait["day"] == 1
    assert told == ["A day later the river is 5 feet deep."]
    again, _ = cross("wait", 7, [999] * 5 + [0])
    assert again["river"] == 2


def test_buying_takes_cash_here_and_a_quarter_more_at_a_fort():
    st = fresh(cash=80000, oxen=0, food=0, ammo=0, parts=0)
    told: list[str] = []
    tm.buy(st, told, "oxen=4+food=900+ammo=100+parts=3+medicine=3")
    assert (st["oxen"], st["food"], st["ammo"], st["parts"], st["medicine"]) == (
        4,
        900,
        100,
        3,
        3,
    )
    assert st["cash"] == 80000 - (12000 + 18000 + 2000 + 3000 + 3600)
    assert told == [
        "You buy 4 oxen, 900 food, 100 ammo, 3 parts, 3 medicine for $386.00."
    ]
    st = fresh(cash=80000, miles=304, food=0)
    told = []
    tm.buy(st, told, "food=100+oxen=1")
    assert st["cash"] == 80000 - (2500 + 3750) and told == [
        "You buy 100 food, 1 oxen for $62.50."
    ]
    for spec, why in (("oxen=4+oxen=1", "oxen=1"), ("horses=1", "horses=1"), ("food=x", "food=x"),
                      ("food=0", "food=0"), ("food=-1", "food=-1"), ("food", "'food'"), ("", "''"),
                      ("food=1+", "''")):  # fmt: skip
        try:
            tm.buy(fresh(), [], spec)
        except ValueError as e:
            assert why in str(e), spec
        else:
            raise AssertionError(spec)
    try:
        tm.buy(fresh(cash=999), [], "oxen=34")
    except ValueError as e:
        assert "costs $1020.00 and you have $9.99" in str(e)
    else:
        raise AssertionError("bought what it couldn't pay for")
    try:
        tm.buy(fresh(miles=50), [], "food=1")
    except ValueError as e:
        assert "Independence and at each fort" in str(e)
    else:
        raise AssertionError("bought on the open road")
    assert fresh(cash=2000).get("cash") == 2000
    st = fresh(cash=2000, oxen=0)
    tm.buy(st, [], "food=100")
    assert st["cash"] == 0  # all of it, exactly, can be spent


def test_a_hunt_spends_up_to_ten_rounds_and_brings_meat_or_nothing():
    quiet = [999] * 5  # the day's sickness draws come first
    st = fresh(ammo=50, food=100)
    told: list[str] = []
    tm.hunt(st, Fake(*quiet, 99, 49), told)
    assert st["ammo"] == 40 and st["food"] == 100 - 15 + 149 and st["day"] == 1
    assert told == ["You fire 10 rounds and bring back 149 lb of meat."]
    st = fresh(ammo=4, food=100)
    told = []
    tm.hunt(st, Fake(*quiet, 30, 0), told)
    assert st["ammo"] == 0 and st["food"] == 100 - 15 + 40
    assert told == ["You fire 4 rounds and bring back 40 lb of meat."]
    st = fresh(ammo=30, food=100)
    told = []
    tm.hunt(st, Fake(*quiet, 29), told)
    assert st["ammo"] == 20 and st["food"] == 85
    assert told == ["You fire 10 rounds and bring nothing back."]
    try:
        tm.hunt(fresh(ammo=0), Fake(), [])
    except ValueError as e:
        assert "no ammunition" in str(e)
    else:
        raise AssertionError("hunted with no ammunition")


def test_a_move_is_one_of_the_words_and_the_state_is_told_after_it():
    st = fresh(day=40)
    told = tm.act(st, Fake(), "rest")
    assert st["day"] == 43 and st["food"] == 1000 - 45
    assert told == tm.report(st)
    assert told[0] == ("April 13: mile 0 of 2000. Food 955 lb, ammo 50, oxen 4, parts 1, "
                       "medicine 0, cash $500.00.")  # fmt: skip
    assert told[1] == f"Party: {', '.join(p['name'] for p in st['people'])}."
    st = fresh()
    st["people"][1]["ill"] = True
    assert f"{st['people'][1]['name']} (ill)" in tm.report(st)[1]
    st = fresh()
    tm.act(st, Fake(), "rest/bare")
    assert st["food"] == 1000 - 15 and st["day"] == 3
    st = fresh()
    tm.act(st, Fake(), "go/grueling/bare")
    assert (st["miles"], st["river"], st["day"], st["food"]) == (102, 7, 6, 970)
    st = fresh(day=273)
    told = tm.act(st, Fake(), "rest")
    assert st["day"] == 275 and told == [
        "Snow closes the trail; you winter where you are."
    ]
    st = fresh(river=4)
    told = tm.act(st, Fake(), "wait")
    assert told[0].startswith("A day later")
    st = fresh(oxen=0)
    told = tm.act(fresh(oxen=0, miles=0, cash=3000), Fake(), "rest")
    assert told[0].startswith(
        "March 4:"
    )  # at the store with the price of an ox: not stranded
    st = fresh(oxen=0, miles=0, cash=2999)
    assert tm.act(st, Fake(), "rest")[-1] == "With no oxen you can go no further."
    st = fresh(oxen=0, miles=50, cash=99999)
    assert tm.act(st, Fake(), "rest")[-1] == "With no oxen you can go no further."
    assert st["status"] == "lost"


def test_moves_it_cannot_use_are_refused_by_name():
    for move in ("run", "go/steady", "go/fast/filling", "go/steady/lots", "go/a/b/c",
                 "rest/lots", "rest/bare/x", "hunt/now", "ford/now", "buy", "buy/a/b",
                 "GO", "", "go ", "walk/1"):  # fmt: skip
        try:
            tm.act(fresh(), Fake(), move)
        except ValueError as e:
            assert "isn't one of" in str(e) or "isn't a move" in str(e), move
        else:
            raise AssertionError(move)
    for move in ("ford", "ferry", "wait"):
        try:
            tm.act(fresh(), Fake(), move)
        except ValueError as e:
            assert "there's no river here" in str(e)
        else:
            raise AssertionError(move)
    for move in ("go", "rest", "hunt", "buy/food=1", "go/steady/filling"):
        try:
            tm.act(fresh(river=3), Fake(), move)
        except ValueError as e:
            assert "a river lies ahead; ford, ferry or wait" in str(e)
        else:
            raise AssertionError(move)


def policy(text: str, seed: str) -> list[str]:
    """A plain player: stocks up, hunts when food is low, fords the shallow."""
    moves = [KIT]
    while len(moves) < 250:
        g = tm.game(tm.seed_of(seed), moves)
        if g["status"] != "open":
            return moves
        said = " ".join(g["told"][-1]) if g["told"] else ""
        if "feet deep" in said:
            depth = int(re.search(r"It is (\d+) feet", said).group(1))
            moves.append("ferry" if depth > 4 else "ford")
        elif "store is open" in said:
            moves.append("buy/food=200+ammo=20")
        elif g["food"] < 300 and g["ammo"] > 0:
            moves.append("hunt")
        else:
            moves.append("go")
    raise AssertionError("a game that never ends")


def test_whole_games_end_won_or_lost_and_check_plays_them_again(tmp_path):
    b = make(tmp_path)
    seen = set()
    for i in range(5):
        seed = f"road{i}"
        moves = policy(KIT, seed)
        got = run(
            "--box", str(b), "play", "--seed", seed, "--moves", ",".join(moves), *NOW
        )
        assert got.returncode == 0, got.stderr
        row = last(b)
        seen.add(row["status"])
        assert row["status"] in ("won", "lost") and row["moves"] == moves
        assert row["kind"] == "trail" and row["who"] == "trail" and row["by"] == "given"
        assert (
            f"{row['status']}: mile {row['miles']} of 2000, {len(row['alive'])} of 5 alive"
            in got.stdout
        )
        assert got.stdout.startswith(
            "You leave Independence with $800.00. 5 in the party: "
        )
        assert (
            "\n> buy/oxen=4+food=900+ammo=100+parts=3+medicine=3\nYou buy 4 oxen"
            in got.stdout
        )
        more = run(
            "--box",
            str(b),
            "play",
            "--seed",
            seed,
            "--moves",
            ",".join([*moves, "rest"]),
        )
        assert more.returncode == 2 and "already over" in more.stderr
    assert "won" in seen and "lost" in seen
    assert run("--box", str(b), "check").stdout.startswith("5 games on the record")


def test_check_names_what_changed_and_the_tip_is_the_seed(tmp_path):
    b = make(tmp_path)
    tip = last(b)["hash"]
    got = run("--box", str(b), "play", "--moves", "buy/food=10", *NOW)
    assert got.returncode == 0 and "open: mile 0 of 2000, 5 of 5 alive" in got.stdout
    row = last(b)
    assert row["seed"] == tip and row["by"] == "tip"
    assert (row["food"], row["cash"], row["ammo"], row["oxen"], row["day"]) == (
        10,
        79800,
        0,
        0,
        0,
    )
    run("--box", str(b), "play", *NOW)
    got = run("--box", str(b), "check")
    assert (
        got.returncode == 0 and "2 games on the record; every one holds." in got.stdout
    )
    rows, _ = tm.kernel.read(b / "record.jsonl")
    for key, bad in (("told", [["x"]]), ("opening", ["x"]), ("status", "won"), ("day", 9),
                     ("miles", 9), ("alive", []), ("food", 9), ("ammo", 9), ("oxen", 9),
                     ("cash", 9)):  # fmt: skip
        assert tm.check([*rows[:1], dict(rows[1], **{key: bad})]) == (
            0,
            f"row 1: its {key} isn't what its seed gives",
        )
    moved = dict(rows[2], seed="0" * 64)
    assert tm.check(rows[:2] + [moved]) == (
        1,
        "row 2: its seed isn't the hash of the row before it",
    )
    assert tm.check([*rows[:1], dict(rows[1], moves=["z"])])[1].startswith(
        "row 1: 'z' isn't a move"
    )
    assert (
        tm.check([*rows[:1], {k: v for k, v in rows[1].items() if k != "told"}])[0] == 0
    )


def test_a_bad_command_line_or_record_is_refused_and_nothing_is_written(tmp_path):
    b = make(tmp_path)
    for moves in (
        "run",
        "go/fast/filling",
        "go",
        "ford",
        "hunt",
        "buy/oxen=999",
        "buy/food=1,rest/x",
    ):
        got = run("--box", str(b), "play", "--seed", "s", "--moves", moves)
        assert got.returncode == 2 and "refused" in got.stderr, moves
    got = run(
        "--box", str(b), "play", "--seed", "s", "--moves", ",".join(["rest"] * 301)
    )
    assert got.returncode == 2 and "at most 300 moves" in got.stderr
    for argv in ([], ["--box", str(b)], ["--box", str(b), "toss"]):
        got = run(*argv)
        assert got.returncode == 2 and "play_trail.py" in got.stderr
    assert "not a kernel box" in run("--box", str(tmp_path), "check").stderr
    assert len((b / "record.jsonl").read_text().splitlines()) == 1
    rec = b / "record.jsonl"
    rec.write_bytes(rec.read_bytes().replace(b'"boot"', b'"booT"', 1))
    assert "doesn't verify" in run("--box", str(b), "check").stderr
    assert "doesn't verify" in run("--box", str(b), "play").stderr


def test_one_game_is_said_as_one_and_an_empty_record_holds(tmp_path):
    b = make(tmp_path)
    assert "0 games on the record" in run("--box", str(b), "check").stdout
    run("--box", str(b), "play", *NOW)
    assert "1 game on the record; every" in run("--box", str(b), "check").stdout


def test_the_stream_rejects_past_its_cap_and_replays_word_for_word():
    """A seeded stream replays exactly (its promise), so its draws are pinned."""
    s = tm.Stream(b"seed")
    assert [s.u32() for _ in range(4)] == [
        439407552,
        1927608750,
        3913929810,
        1422432220,
    ]
    s = tm.Stream(b"seed")
    got = [s.below(3 << 30) for _ in range(8)]
    assert got == [439407552, 1927608750, 1422432220, 799538456,
                   611338437, 2007642807, 2712823856, 2954991248]  # fmt: skip
    assert all(x < 3 << 30 for x in got) and s.n == 11, "three words rejected"
    assert tm.Stream(b"seed").pick("abc") in "abc"
    assert sorted(tm.Stream(b"k").shuffled(range(7))) == list(range(7))
