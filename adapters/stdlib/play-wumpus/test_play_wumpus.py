"""wumpus: a cave from the bot's stream, every move told and played again by check."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("play-wumpus", HERE / "play_wumpus.py")
wm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wm)
NOW = ["--now", "2026-11-01T09:00:00Z"]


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
        [sys.executable, str(HERE / "play_wumpus.py"), *argv],
        capture_output=True,
        text=True,
    )


def last(b: Path) -> dict:
    return json.loads((b / "record.jsonl").read_text().splitlines()[-1])


def way(a: int, b: int) -> list[int]:
    """The shortest run of rooms from a to b, not counting a."""
    came, q = {a: None}, deque([a])
    while q:
        x = q.popleft()
        for y in wm.CAVE[x]:
            if y not in came:
                came[y] = x
                q.append(y)
    out = [b]
    while came[out[-1]] != a:
        out.append(came[out[-1]])
    return out[::-1]


def cave_of(seed: str) -> dict:
    return wm.cave(wm.seed_of(seed))[0]


def find(want, moves_for=lambda st: [[]], limit=4000):
    """The first seed, and the moves, for which want(game) holds."""
    for i in range(limit):
        seed = f"s{i}"
        for moves in moves_for(cave_of(seed)):
            try:
                g = wm.game(wm.seed_of(seed), moves)
            except ValueError:
                continue
            if want(g, cave_of(seed)):
                return seed, moves, g
    raise AssertionError("no seed gives it")


def test_the_cave_is_a_dodecahedron():
    c = wm.CAVE
    assert sorted(c) == list(range(1, 21))
    assert all(len(set(t)) == 3 and r not in t for r, t in c.items())
    assert all(r in c[t] for r, ts in c.items() for t in ts)
    assert sum(len(t) for t in c.values()) == 60
    assert max(len(way(1, r)) for r in c if r != 1) == 5  # no room is further


def test_the_same_seed_is_the_same_cave_and_six_rooms_differ():
    one = cave_of("a")
    assert one == cave_of("a")
    assert any(cave_of(t) != one for t in "bcdef")
    for i in range(30):
        st = cave_of(f"x{i}")
        six = [st["you"], st["wumpus"], *st["pits"], *st["bats"]]
        assert len(set(six)) == 6 and all(1 <= r <= 20 for r in six)
        assert st["arrows"] == 5 and st["status"] == "open"
    # frozen: the stream's draws decide this, so a drifting stream shows here
    assert cave_of("hello") == {"you": 5, "wumpus": 14, "pits": [2, 8],
                                "bats": [7, 20], "arrows": 5, "status": "open"}  # fmt: skip
    assert sorted(wm.Stream(b"k").shuffled(range(7))) == list(range(7))


def test_the_room_is_told_with_what_is_smelt_felt_and_heard():
    st = {"you": 5, "wumpus": 14, "pits": [2, 8], "bats": [7, 20]}
    assert wm.sense(st) == ["You are in room 5. Tunnels lead to 1, 4 and 6."]
    st = {"you": 1, "wumpus": 2, "pits": [8, 9], "bats": [5, 9]}
    assert wm.sense(st) == [
        "You are in room 1. Tunnels lead to 2, 5 and 8.",
        "You smell a wumpus.",
        "You feel a draught.",
        "You hear bats.",
    ]
    st = {"you": 1, "wumpus": 2, "pits": [3, 4], "bats": [3, 4]}
    assert wm.sense(st)[1:] == ["You smell a wumpus."]
    st = {"you": 1, "wumpus": 9, "pits": [5, 9], "bats": [3, 4]}
    assert wm.sense(st)[1:] == ["You feel a draught."]
    st = {"you": 1, "wumpus": 9, "pits": [3, 4], "bats": [8, 9]}
    assert wm.sense(st)[1:] == ["You hear bats."]


def test_an_arrow_down_the_tunnels_finds_the_wumpus_and_wins(tmp_path):
    b = make(tmp_path)
    st = cave_of("w")
    path = way(st["you"], st["wumpus"])
    shot = "s" + "-".join(map(str, path))
    got = run("--box", str(b), "play", "--seed", "w", "--moves", shot, *NOW)
    assert got.returncode == 0 and "won: 4 arrows left" in got.stdout
    assert "The arrow finds the wumpus. You win!" in got.stdout
    row = last(b)
    assert row["kind"] == "wumpus" and row["who"] == "wumpus" and row["by"] == "given"
    assert row["status"] == "won" and row["arrows"] == 4 and row["moves"] == [shot]
    assert row["told"] == [["The arrow finds the wumpus. You win!"]]
    assert "wumpus" not in row and "pits" not in row and "bats" not in row
    assert run("--box", str(b), "check").stdout.startswith("1 game on the record")


def test_a_pit_ends_the_game_and_a_move_after_it_is_refused(tmp_path):
    b = make(tmp_path)
    seed, moves, g = find(
        lambda g, st: g["status"] == "lost",
        lambda st: [[f"m{p}"] for p in st["pits"] if p in wm.CAVE[st["you"]]],
    )
    assert g["told"] == [
        [f"You walk to room {moves[0][1:]}.", "You fall into a bottomless pit."]
    ]
    got = run("--box", str(b), "play", "--seed", seed, "--moves", moves[0], *NOW)
    assert got.returncode == 0 and "lost: 5 arrows left" in got.stdout
    more = run("--box", str(b), "play", "--seed", seed, "--moves", f"{moves[0]},m1")
    assert more.returncode == 2 and "already over" in more.stderr


def test_bats_carry_you_to_a_random_room_and_the_new_room_counts():
    seed, moves, g = find(
        lambda g, st: (
            sum("Giant bats" in t for t in g["told"][0]) == 1 and g["status"] == "open"
        ),
        lambda st: [[f"m{x}"] for x in st["bats"] if x in wm.CAVE[st["you"]]],
    )
    said = g["told"][0]
    assert said[0] == f"You walk to room {moves[0][1:]}."
    assert said[1].startswith("Giant bats carry you off to room ")
    to = int(said[1].split("room ")[1].rstrip("."))
    assert g["room"] == to and said[2].startswith(f"You are in room {to}.")
    # carried into a pit, or a wumpus, is still the end
    seed, moves, g = find(
        lambda g, st: g["status"] == "lost" and "Giant bats" in " ".join(g["told"][0]),
        lambda st: [[f"m{x}"] for x in st["bats"] if x in wm.CAVE[st["you"]]],
    )
    assert g["told"][0][-1] in (
        "You fall into a bottomless pit.",
        "You bump the wumpus and it eats you.",
    )


def test_walking_into_the_wumpus_wakes_it_and_it_eats_you_one_time_in_four():
    def into(st):
        return [[f"m{st['wumpus']}"]] if st["wumpus"] in wm.CAVE[st["you"]] else []

    _, _, off = find(
        lambda g, st: g["status"] == "open" and "bump" in g["told"][0][1], into
    )
    assert off["told"][0][1] == "You bump the wumpus. It hurries off down a tunnel."
    _, _, ate = find(
        lambda g, st: g["status"] == "lost" and "eats" in g["told"][0][-1], into
    )
    assert ate["told"][0][1] == "You bump the wumpus and it eats you."
    assert len(ate["told"][0]) == 2
    eaten = n = 0
    for i in range(400):
        st = cave_of(f"q{i}")
        if st["wumpus"] in wm.CAVE[st["you"]]:
            n += 1
            g = wm.game(wm.seed_of(f"q{i}"), [f"m{st['wumpus']}"])
            eaten += g["told"][0][1].endswith("eats you.")
    assert n > 20 and 0 < eaten < n // 2


def test_an_arrow_off_the_tunnels_strays_and_one_can_come_back_to_you():
    def far(st):
        return [
            [f"s{a}-{b}"]
            for a in wm.CAVE[st["you"]]
            for b in range(1, 21)
            if b not in wm.CAVE[a] and b != a and b != st["you"]
        ]

    _, _, g = find(lambda g, st: "strays" in " ".join(g["told"][0]), far)
    assert "The arrow strays down a tunnel of its own." in g["told"][0]
    _, _, me = find(
        lambda g, st: g["status"] == "lost" and "comes back" in g["told"][0][-1], far
    )
    assert me["told"][0][-1] == "The arrow comes back and finds you."
    assert me["arrows"] == 4


def test_a_miss_wakes_the_wumpus_which_may_come_in_and_eat_you():
    def miss(st):
        return [[f"s{r}"] for r in wm.CAVE[st["you"]] if r != st["wumpus"]]

    _, _, quiet = find(
        lambda g, st: g["status"] == "open" and "Far off" not in " ".join(g["told"][0]),
        miss,
    )
    assert quiet["told"][0][0] == "The arrow clatters against rock and finds nothing."
    _, _, loud = find(
        lambda g, st: (
            g["status"] == "open" and "Far off, something big moves." in g["told"][0]
        ),
        miss,
    )
    assert loud["told"][0][1] == "Far off, something big moves."
    _, _, ate = find(
        lambda g, st: g["status"] == "lost" and "comes in" in g["told"][0][-1], miss
    )
    assert ate["told"][0][-1] == "The wumpus comes in and eats you."


def test_five_misses_leave_no_arrows_and_lose():
    def five(st):
        r = next(r for r in wm.CAVE[st["you"]] if r != st["wumpus"])
        return [[f"s{r}"] * 5]

    _, _, g = find(lambda g, st: g["status"] == "lost" and g["arrows"] == 0, five)
    assert g["told"][-1][-1] == "You have no arrows left."
    _, _, one = find(
        lambda g, st: g["status"] == "open" and g["arrows"] == 4,
        lambda st: [[f"s{r}"] for r in wm.CAVE[st["you"]]],
    )
    assert one["arrows"] == 4


def test_check_plays_every_game_again_and_names_what_changed(tmp_path):
    b = make(tmp_path)
    st = cave_of("k")
    run(
        "--box",
        str(b),
        "play",
        "--seed",
        "k",
        "--moves",
        "s" + "-".join(map(str, way(st["you"], st["wumpus"]))),
        *NOW,
    )
    run("--box", str(b), "play", *NOW)
    got = run("--box", str(b), "check")
    assert (
        got.returncode == 0 and "2 games on the record; every one holds." in got.stdout
    )
    rows, _ = wm.kernel.read(b / "record.jsonl")
    for key, bad in (
        ("told", [["x"]]),
        ("arrows", 9),
        ("room", 99),
        ("status", "lost"),
        ("opening", ["x"]),
    ):
        flipped = dict(rows[1], **{key: bad})
        assert wm.check([*rows[:1], flipped]) == (
            0,
            f"row 1: its {key} isn't what its seed gives",
        )
    moved = dict(rows[2], seed="0" * 64)
    assert wm.check(rows[:2] + [moved]) == (
        1,
        "row 2: its seed isn't the hash of the row before it",
    )
    broken = dict(rows[1], moves=["z"])
    assert wm.check([*rows[:1], broken])[1].startswith("row 1: 'z' isn't a move")
    assert (
        wm.check([*rows[:1], {k: v for k, v in rows[1].items() if k != "told"}])[0] == 0
    )


def test_no_moves_leaves_the_game_open_and_the_seed_is_the_tip(tmp_path):
    b = make(tmp_path)
    tip = last(b)["hash"]
    got = run("--box", str(b), "play", *NOW)
    assert got.returncode == 0 and "open: 5 arrows left" in got.stdout
    assert got.stdout.startswith("You are in room ")
    row = last(b)
    assert row["seed"] == tip and row["by"] == "tip" and row["moves"] == []
    assert run("--box", str(b), "check").stdout.startswith("1 game on the record")
    assert "1 arrow left" not in got.stdout


def test_moves_are_told_back_in_order_and_one_arrow_is_said_as_one(tmp_path):
    g = wm.game(wm.seed_of("hello"), ["m1", "m5"])
    out = wm.transcript(g)
    assert out.startswith(g["opening"][0]) and "\n> m1\nYou walk to room 1." in out
    assert out.index("> m1") < out.index("> m5")
    seed, moves, g = find(
        lambda g, st: g["arrows"] == 1 and g["status"] == "open",
        lambda st: [[f"s{r}" for r in wm.CAVE[st["you"]] if r != st["wumpus"]][:1] * 4],
    )
    b = make(tmp_path)
    got = run("--box", str(b), "play", "--seed", seed, "--moves", ",".join(moves), *NOW)
    assert "open: 1 arrow left   (row 1)" in got.stdout


def test_moves_it_cannot_use_are_refused(tmp_path):
    b = make(tmp_path)
    st = cave_of("s")
    far = next(
        r for r in range(1, 21) if r != st["you"] and r not in wm.CAVE[st["you"]]
    )
    near = wm.CAVE[st["you"]][0]
    bad = [f"m{far}", "m0", "m21", "m", "x5", "5", "M5", "s", "s0", "s21", "s1-2-3-4-5-6",
           f"s{near}-{st['you']}-{near}", "s1-", "s-1", "s1--2", "m1-2"]  # fmt: skip
    for m in bad:
        got = run("--box", str(b), "play", "--seed", "s", "--moves", m)
        assert got.returncode == 2 and "refused" in got.stderr, m
    got = run("--box", str(b), "play", "--seed", "s", "--moves", ",".join(["s1"] * 201))
    assert got.returncode == 2 and "at most 200 moves" in got.stderr
    for argv in ([], ["--box", str(b)], ["--box", str(b), "toss"]):
        got = run(*argv)
        assert got.returncode == 2 and "play_wumpus.py" in got.stderr
    assert "not a kernel box" in run("--box", str(tmp_path), "check").stderr
    assert (
        len((b / "record.jsonl").read_text().splitlines()) == 1
    )  # nothing was written
    rec = b / "record.jsonl"
    rec.write_bytes(rec.read_bytes().replace(b'"boot"', b'"booT"', 1))
    assert "doesn't verify" in run("--box", str(b), "check").stderr
    assert "doesn't verify" in run("--box", str(b), "play").stderr


def test_one_game_is_said_as_one_and_an_empty_record_holds(tmp_path):
    b = make(tmp_path)
    assert "0 games on the record" in run("--box", str(b), "check").stdout


def test_the_stream_rejects_past_its_cap_and_replays_word_for_word():
    """A seeded stream replays exactly (its promise), so its draws are pinned."""
    s = wm.Stream(b"seed")
    assert [s.u32() for _ in range(4)] == [
        439407552,
        1927608750,
        3913929810,
        1422432220,
    ]
    s = wm.Stream(b"seed")
    got = [s.below(3 << 30) for _ in range(8)]
    assert got == [439407552, 1927608750, 1422432220, 799538456,
                   611338437, 2007642807, 2712823856, 2954991248]  # fmt: skip
    assert all(x < 3 << 30 for x in got) and s.n == 11, "three words rejected"
    assert wm.Stream(b"seed").pick("abc") in "abc"
