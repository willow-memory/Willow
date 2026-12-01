"""play_ten_thousand.py: 10,000 played on the record, five dice, every throw dice's own row. Python 3.9+.

    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR new [SEATS] [--said | --written]
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR show
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR roll --said FACES
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR write POINTS
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR keep FACE [FACE ...]
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR bank [FACE ...]
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR check

One to four seats, north, east, south and west, and five dice. A turn
starts with all five thrown. From each throw the seat sets aside dice
that score, at least one, and then either throws the dice left (`keep 1
5` sets a 1 and a 5 aside and throws the other three) or stops and keeps
the turn's points (`bank 1 5`; `bank` alone sets aside everything in the
throw that scores). When all five have been set aside, all five are
thrown again. A throw with nothing in it that scores ends the turn, and
the turn's points are lost. Each throw is the dice add-on's own roll row,
seeded by the record's tip, so nobody picks the faces.

What scores: a 1 is 100 and a 5 is 50; three of a face is 100 times the
face, and three 1s are 1,000; all five dice in a row, 1 to 5 or 2 to 6,
are 500. Past the three only 1s and 5s score, so four 6s are 600 and four
1s are 1,100. A seat is on the board once it keeps 500 or more from one
turn, and can't keep less until then. The first seat to 10,000 wins, and
the game stops there.

A table that throws its own dice opens with `new --said`. Then nothing is
thrown for it: each throw is made at the table and said, `roll --said
1,5,2`, as many dice as the seat has left, and kept as said by the dice
add-on (a roll with no seed, marked so). Its honesty is the table watching.

A table keeping score the paper way opens with `new --written`: the dice
are thrown and nobody says them, and each turn is one line, the points the
seat kept, `write 650`, or `write 0` when the turn made nothing. Points
come in 50s, a seat's first are 500 or more, and the game stops at 10,000.
A game is one of the three from its first row to its last.

Each throw, each setting aside and each turn kept is a row through the
kernel's own `append`. `check` plays every game on the record again from
its first row: every throw dice's own, thrown straight before its row, as
many dice as the seat had left; the dice set aside ones in the throw, and
every one scoring; every point as the dice give. The first that isn't is
named.

Exit codes, the kernel's: 0 done, or every game holds; 2 refused.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "play-dice"))
import play_dice  # noqa: E402
import kernel  # noqa: E402

DICE = HERE.parent / "play-dice" / "play_dice.py"
OPEN, THROW, KEEP, BANK, WRITE = "ten-thousand-open", "ten-thousand-throw", "ten-thousand-keep", "ten-thousand-bank", "ten-thousand-write"  # fmt: skip
KINDS = (OPEN, THROW, KEEP, BANK, WRITE)
WHO = "ten-thousand"
SEATS = ("north", "east", "south", "west")
FIVE, TARGET, ON_BOARD = 5, 10_000, 500
STRAIGHTS = ([1, 2, 3, 4, 5], [2, 3, 4, 5, 6])
SINGLE = {1: 100, 5: 50}
HOW = {False: "thrown on the record", True: "said at the table"}
#: whose dice a game plays with: the record's, the table's said throw by throw, or the table's with only the points written
HOWS = ("record", "said", "written")
STEP = 50  # every score is so many of these


# ── the rules ────────────────────────────────────────────────────────────────
def three(face: int) -> int:
    return 1000 if face == 1 else 100 * face


def points(aside: list[int]) -> int:
    """What dice set aside score together; ValueError if one of them doesn't
    score. The family's table: five dice, and past three of a face only 1s
    and 5s count."""
    if not aside:
        raise ValueError("set aside at least one die that scores")
    if sorted(aside) in STRAIGHTS:
        return 500
    total = 0
    for face, n in sorted(Counter(aside).items()):
        if n >= 3:
            total, n = total + three(face), n - 3
        if n and face not in SINGLE:
            raise ValueError(f"a {face} doesn't score on its own: three of them do")
        total += n * SINGLE.get(face, 0)
    return total


def best(dice: list[int]) -> list[int]:
    """Every die of a throw that scores, taken for the most it gives; none if
    the throw has nothing in it."""
    if sorted(dice) in STRAIGHTS:
        return list(dice)
    count, taken, out = Counter(dice), Counter(), []
    for d in dice:
        if d in SINGLE or (count[d] >= 3 and taken[d] < 3):
            out.append(d)
            taken[d] += 1
    return out


class Game:
    """A game of 10,000 as its rows say it went; ValueError at the first row
    the rules don't allow."""

    def __init__(self, seats: int = 2, how: str = "record"):
        if not (type(seats) is int and 1 <= seats <= len(SEATS)):
            raise ValueError(f"a game seats 1 to {len(SEATS)}")
        if how not in HOWS:
            raise ValueError(
                "a game's dice are the record's, said at the table, or written a turn at a time"
            )
        self.seats, self.how = seats, how
        self.table, self.written = how == "said", how == "written"
        self.scores, self.on_board = [0] * seats, [False] * seats
        self.turn, self.pot, self.hand, self.dice = 0, 0, FIVE, None
        self.last, self.over = None, False

    def wanted(self) -> str:
        """The dice the next throw throws; ValueError if no throw is due."""
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        if self.written:
            raise ValueError("this game is written a turn at a time: write POINTS")
        if self.dice is not None:
            raise ValueError(
                f"{SEATS[self.turn]} has a throw on the table: keep or bank"
            )
        return f"{self.hand}d6"

    def throw(self, faces: list[int]) -> dict:
        spec = self.wanted()
        if len(faces) != self.hand:
            raise ValueError(f"the throw is {spec}")
        seat = self.turn
        if best(faces):
            self.dice = list(faces)
            return {"seat": SEATS[seat], "dice": list(faces), "bust": False}
        self.last = {
            "seat": SEATS[seat],
            "dice": list(faces),
            "bust": True,
            "lost": self.pot,
        }
        self._next()
        return self.last

    def _aside(self, aside: list[int]) -> int:
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        if self.written:
            raise ValueError("this game is written a turn at a time: write POINTS")
        if self.dice is None:
            raise ValueError("no throw is on the table")
        if any(type(f) is not int for f in aside):
            raise ValueError("a die set aside is a face, 1 to 6")
        if Counter(aside) - Counter(self.dice):
            raise ValueError(f"{' '.join(map(str, aside))} isn't in the throw, {' '.join(map(str, self.dice))}")  # fmt: skip
        return points(aside)

    def keep(self, aside: list[int]) -> dict:
        got = self._aside(aside)
        left = len(self.dice) - len(aside)
        self.pot, self.hand, self.dice = self.pot + got, left or FIVE, None
        return {
            "seat": SEATS[self.turn],
            "aside": list(aside),
            "points": got,
            "pot": self.pot,
            "hand": self.hand,
        }

    def bank(self, aside: list[int]) -> dict:
        got = self._aside(aside)
        seat, pot = self.turn, self.pot + got
        if not self.on_board[seat] and pot < ON_BOARD:
            raise ValueError(f"{SEATS[seat]} isn't on the board: {ON_BOARD} in one turn gets on, and this is {pot}")  # fmt: skip
        self.scores[seat] += pot
        self.on_board[seat] = True
        self.last = {
            "seat": SEATS[seat],
            "aside": list(aside),
            "points": got,
            "pot": pot,
            "score": self.scores[seat],
        }
        self.over = self.scores[seat] >= TARGET
        if not self.over:
            self._next()
        return self.last

    def write(self, points_: int) -> dict:
        """A turn written the paper way: the points the seat kept, 0 for none."""
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        if not self.written:
            raise ValueError("this game's dice are on the record: keep or bank")
        if type(points_) is not int or points_ < 0 or points_ % STEP:
            raise ValueError(
                f"{points_} isn't a turn's points: they come in {STEP}s, and 0 is a turn that made nothing"
            )
        seat = self.turn
        if points_ and not self.on_board[seat] and points_ < ON_BOARD:
            raise ValueError(f"{SEATS[seat]} isn't on the board: {ON_BOARD} in one turn gets on, so {points_} is written 0")  # fmt: skip
        self.scores[seat] += points_
        self.on_board[seat] = self.on_board[seat] or points_ > 0
        self.last = {"seat": SEATS[seat], "points": points_, "score": self.scores[seat]}
        self.over = self.scores[seat] >= TARGET
        if not self.over:
            self._next()
        return self.last

    def _next(self) -> None:
        self.turn, self.pot, self.hand, self.dice = (
            (self.turn + 1) % self.seats,
            0,
            FIVE,
            None,
        )

    def result(self) -> str:
        if not self.over:
            return "on"
        best_, rest = max(self.scores), sorted(self.scores, reverse=True)[1:]
        won = SEATS[self.scores.index(best_)]
        return f"{won} won, {best_}" + (
            f" to {', '.join(map(str, rest))}" if rest else ""
        )


def games(rows: list[dict]) -> list[dict]:
    out: dict[int, dict] = {}
    for r in rows:
        if r["kind"] == OPEN:
            out[r["n"]] = {"open": r, "rows": []}
        elif r["kind"] in KINDS and r.get("game") in out:
            out[r["game"]]["rows"].append(r)
    return list(out.values())


def faces_of(row: dict) -> list[int]:
    return [abs(f) for group in row["faces"] for f in group]


def thrown(rows: list[dict], r: dict, g: Game) -> list[int]:
    """The faces a throw row names: dice's row straight before it."""
    spec = g.wanted()
    n = r.get("roll")
    if n != r["n"] - 1 or rows[n].get("kind") != "roll" or rows[n].get("dice") != spec:
        raise ValueError(f"its dice aren't a {spec} throw straight before it")
    if (rows[n].get("generator") == play_dice.SAID) != g.table:
        raise ValueError(
            f"its dice were {HOW[not g.table]}, and this game's are {HOW[g.table]}"
        )
    return faces_of(rows[n])


def replay(rows: list[dict], game: dict) -> Game:
    """The game its rows make, or ValueError naming the first row that isn't."""
    try:
        g = Game(game["open"].get("seats"), game["open"].get("throws", "record"))
    except ValueError as e:
        raise ValueError(f"row {game['open']['n']}: {e}") from None
    for r in game["rows"]:
        where = f"row {r['n']} (game {game['open']['n']})"
        try:
            if r.get("seat") != SEATS[g.turn] and not g.over:
                raise ValueError(f"it is {SEATS[g.turn]}'s turn")
            if r["kind"] == WRITE:
                said = g.write(r.get("points"))
                said, what = (
                    {**said, "result": g.result()},
                    f"that makes {said['score']} in all, {g.result()}",
                )
            elif r["kind"] == THROW:
                said = g.throw(thrown(rows, r, g))
                what = f"the dice are {' '.join(map(str, said['dice']))}" + (f", nothing scores and {said['lost']} is lost" if said["bust"] else "")  # fmt: skip
            else:
                aside = r.get("aside")
                if type(aside) is not list:
                    raise ValueError("it says the dice set aside, a list")
                said = (g.keep if r["kind"] == KEEP else g.bank)(aside)
                what = f"the dice give {said['points']}, {said['pot']} this turn"
                if r["kind"] == BANK:
                    said, what = (
                        {**said, "result": g.result()},
                        f"{what}, {said['score']} in all, {g.result()}",
                    )
            if any(r.get(k) != v for k, v in said.items()):
                raise ValueError(what)
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"{where}: {e}") from None
    return g


def check(rows: list[dict]) -> tuple[int, str | None]:
    _, why = play_dice.check(rows, said=True)
    if why:
        return 0, why
    held, opened = 0, set()
    for r in rows:
        if r["kind"] == OPEN:
            opened.add(r["n"])
        elif r["kind"] in KINDS and r.get("game") not in opened:
            return held, f"row {r['n']}: its game isn't a game opened before it"
    for g in games(rows):
        try:
            replay(rows, g)
        except ValueError as e:
            return held, str(e)
        held += 1
    return held, None


# ── the commands ─────────────────────────────────────────────────────────────
def fail(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def throw_dice(
    box: Path, game_n: int, g: Game, ts: str, said: list[int] | None = None
) -> list[str]:
    """Throw for the seat whose turn it is, dice's own row then the throw's
    row. On the record, again for the next seat while a throw has nothing in
    it; at a table that throws its own, the one throw said. What happened, a
    line a throw that scored nothing. The rules are asked first: a throw the
    game refuses is never thrown."""
    spec = g.wanted()
    if (said is not None) != g.table:
        raise ValueError(
            f"this table throws its own dice: say them, roll --said FACES, {g.hand} of them"
            if g.table
            else "this game's dice are thrown on the record, not said"
        )
    if said is not None and len(said) != g.hand:
        raise ValueError(f"the throw is {spec}: say {g.hand} faces")
    lines = []
    while True:
        how = (
            ["said", g.wanted(), ",".join(map(str, said))]
            if g.table
            else ["roll", g.wanted()]
        )
        got = subprocess.run([sys.executable, str(DICE), "--box", str(box), *how, "--now", ts],
                             capture_output=True, text=True, check=False)  # fmt: skip
        rows, _ = kernel.read(box / "record.jsonl")
        if got.returncode != 0 or rows[-1].get("kind") != "roll":
            raise RuntimeError(
                "dice refused the throw: " + (got.stderr or got.stdout).strip()
            )
        t = g.throw(faces_of(rows[-1]))
        row = kernel.append(
            box, ts, THROW, who=WHO, game=game_n, roll=rows[-1]["n"], **t
        )
        if t["bust"]:
            lines.append(f"{t['seat']} throws {' '.join(map(str, t['dice']))}: nothing scores, {t['lost']} lost   (row {row['n']})")  # fmt: skip
        if g.table or not t["bust"]:
            return lines


def current(box: Path):
    rows, _ = kernel.read(box / "record.jsonl")
    gs = games(rows)
    return rows, (gs[-1] if gs else None), (replay(rows, gs[-1]) if gs else None)


def standing(g: Game) -> str:
    if g.over:
        return f"the game is over: {g.result()}"
    seat = SEATS[g.turn]
    on = (
        ""
        if g.on_board[g.turn]
        else f", not on the board ({ON_BOARD} in one turn gets on)"
    )
    if g.written:
        return f"{seat} to write: write POINTS   (0 for a turn that made nothing{on})"
    if g.dice is None:
        return f"{seat} to throw {g.hand}: roll --said {','.join('F' * g.hand)}   ({g.pot} this turn{on})"
    return (
        f"{seat}: {' '.join(map(str, g.dice))}   ({g.pot} this turn{on}; keep or bank)"
    )


def picture(g: Game) -> str:
    out = [
        f"{SEATS[s]:<6} {g.scores[s]:>6}{'' if g.on_board[s] else '   not on the board'}"
        for s in range(g.seats)
    ]
    return "\n".join(out) + "\n\n" + standing(g)


OWN = {
    "record": "",
    "said": ", the table's own dice",
    "written": ", written a turn at a time",
}


def cmd_new(box: Path, seats: str, how: str, ts: str) -> int:
    _, gm, g = current(box)
    if gm is not None and not g.over:
        return fail(f"the game opened at row {gm['open']['n']} isn't over")
    try:
        g = Game(int(seats) if seats.isdigit() else None, how)
    except ValueError as e:
        return fail(f"{seats} seats: {e}")
    op = kernel.append(
        box,
        ts,
        OPEN,
        who=WHO,
        seats=g.seats,
        throws=g.how,
        dice=FIVE,
        target=TARGET,
        on_board=ON_BOARD,
    )
    lines = []
    if g.how == "record":
        try:
            lines = throw_dice(box, op["n"], g, ts)
        except RuntimeError as e:
            return fail(str(e))
    own = OWN[g.how]
    print(
        "\n".join(
            [
                f"new game at row {op['n']}, {g.seats} seat{'s' if g.seats != 1 else ''}{own}",
                *lines,
                standing(g),
            ]
        )
    )
    return kernel.ALIVE


def cmd_roll(box: Path, said: str, ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    try:
        lines = throw_dice(
            box, gm["open"]["n"], g, ts, [int(f) for f in said.split(",")]
        )
    except (ValueError, RuntimeError) as e:
        return fail(str(e))
    print("\n".join([*lines, standing(g)]))
    return kernel.ALIVE


def cmd_aside(box: Path, verb: str, faces: list[str], ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    if not all(f in "123456" and len(f) == 1 for f in faces):
        return fail(f"{' '.join(faces)}: the dice set aside are faces, like {verb} 1 5")
    aside = [int(f) for f in faces] or (best(g.dice or []) if verb == "bank" else [])
    try:
        said = (g.keep if verb == "keep" else g.bank)(aside)
    except ValueError as e:
        return fail(str(e))
    game_n, shown = gm["open"]["n"], " ".join(map(str, aside))
    if verb == "keep":
        row = kernel.append(box, ts, KEEP, who=WHO, game=game_n, **said)
        print(f"{said['seat']} sets aside {shown} for {said['points']}, {said['pot']} this turn, and throws {said['hand']}   (row {row['n']})")  # fmt: skip
    else:
        row = kernel.append(
            box, ts, BANK, who=WHO, game=game_n, result=g.result(), **said
        )
        print(f"{said['seat']} sets aside {shown} for {said['points']} and keeps {said['pot']}: {said['score']} in all   (row {row['n']})")  # fmt: skip
    more = []
    if not g.over and g.how == "record":
        try:
            more = throw_dice(box, game_n, g, ts)
        except RuntimeError as e:
            return fail(str(e))
    print("\n".join([*more, standing(g)]))
    return kernel.ALIVE


def cmd_write(box: Path, points_: str, ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    try:
        said = g.write(int(points_) if points_.isdigit() else points_)
    except ValueError as e:
        return fail(str(e))
    row = kernel.append(
        box, ts, WRITE, who=WHO, game=gm["open"]["n"], result=g.result(), **said
    )
    kept = f"keeps {said['points']}" if said["points"] else "keeps nothing"
    print(
        f"{said['seat']} {kept}: {said['score']} in all   (row {row['n']})\n{standing(g)}"
    )
    return kernel.ALIVE


def cmd_show(box: Path) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    print(picture(g))
    return kernel.ALIVE


def cmd_check(box: Path) -> int:
    rows, _ = kernel.read(box / "record.jsonl")
    held, why = check(rows)
    s = "s" if held != 1 else ""
    if why:
        return fail(f"{why} ({held} game{s} before it held)")
    print(f"{held} game{s} of 10,000 on the record; every one holds.")
    return kernel.ALIVE


SAID_FACES = re.compile(r"[1-6](,[1-6])*")


def main(argv: list[str]) -> int:
    opts, args, i = {}, [], 0
    while i < len(argv):
        a, nxt = argv[i], argv[i + 1] if i + 1 < len(argv) else None
        if a in ("--box", "--now"):
            opts[a], i = nxt or "", i + 1
        elif a == "--said" and nxt is not None and SAID_FACES.fullmatch(nxt):
            opts[a], i = nxt, i + 1
        elif a in ("--said", "--written"):
            opts[a] = ""
        else:
            args.append(a)
        i += 1
    verb, said, written = (
        args[0] if args else "",
        opts.get("--said"),
        "--written" in opts,
    )
    shape = (
        (verb in ("show", "check") and len(args) == 1 and said is None)
        or (
            verb == "new"
            and len(args) <= 2
            and said in (None, "")
            and not (said == "" and written)
        )
        or (verb == "roll" and len(args) == 1 and said)
        or (verb == "keep" and 2 <= len(args) <= FIVE + 1 and said is None)
        or (verb == "bank" and len(args) <= FIVE + 1 and said is None)
        or (verb == "write" and len(args) == 2 and said is None)
    ) and (verb == "new" or not written)
    if not opts.get("--box") or not shape:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        return fail("not a kernel box; init first")
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return fail("the record doesn't verify: " + "; ".join(breaks))
    if verb == "check":
        return cmd_check(box)
    _, why = check(rows)
    if why:
        return fail(f"the games on the record don't hold: {why}; check names it")
    if verb == "show":
        return cmd_show(box)
    ts = opts.get("--now") or kernel.now()
    if verb == "new":
        how = "written" if written else "said" if said == "" else "record"
        return cmd_new(box, args[1] if len(args) == 2 else "2", how, ts)
    if verb == "write":
        return cmd_write(box, args[1], ts)
    if verb == "roll":
        return cmd_roll(box, said, ts)
    return cmd_aside(box, verb, args[1:], ts)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
