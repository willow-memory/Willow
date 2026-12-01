"""play_yacht.py: Yacht played on the record, every throw dice's own row. Python 3.9+.

    python adapters/stdlib/play-yacht/play_yacht.py --box DIR new [SEATS] [--said | --written]
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR show
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR roll [FACE ...] [--said FACES]
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR score BOX
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR write BOX SCORE
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR check

One to four seats, north, east, south and west, a card of twelve boxes
each. A turn is up to three throws of five dice. The first throws all
five; `roll 6 6` keeps two sixes and throws the other three again, and
`roll` alone throws all five again. Each throw is the dice add-on's own
roll row, seeded by the record's tip, so nobody picks the faces. Then the
turn is written in one box of the seat's card that is still empty (`score
full-house`), for what the dice give there, nothing if they don't make it.

The boxes: ones, twos, threes, fours, fives and sixes (the sum of that
face), full-house (three of one face and two of another: the sum of the
dice), four-of-a-kind (four times the face), little-straight (1 to 5: 30),
big-straight (2 to 6: 30), choice (the sum of the dice) and yacht (five of
a kind: 50). When every card is full the most points wins.

A table that throws its own dice opens with `new --said`. Then nothing is
thrown for it: each throw is made at the table and said, `roll --said
4,6,1,2,2`, or `roll 6 6 --said 1,2,3` keeping two sixes, and kept as said
by the dice add-on (a roll with no seed, marked so). Its honesty is the
table watching.

A table keeping score the paper way opens with `new --written`: the dice
are thrown and nobody says them, and each turn is one line, the box and
what was scored in it, `write full-house 25`. The box must be empty and the
score one five dice can make there. A game is one of the three from its
first row to its last.

Each throw and each box is a row through the kernel's own `append`.
`check` plays every game on the record again from its first row: every
throw dice's own, thrown straight before its row; the dice kept ones the
seat had; every box empty until then and scored as the dice give. The
first that isn't is named.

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
OPEN, THROW, SCORE, WRITE = "yacht-open", "yacht-throw", "yacht-score", "yacht-write"
KINDS = (OPEN, THROW, SCORE, WRITE)
WHO = "yacht"
SEATS = ("north", "east", "south", "west")
FIVE, THROWS = 5, 3
HOW = {False: "thrown on the record", True: "said at the table"}
#: whose dice a game plays with: the record's, the table's said throw by throw, or the table's with only the score written
HOWS = ("record", "said", "written")
FACES = ("ones", "twos", "threes", "fours", "fives", "sixes")
BOXES = (*FACES, "full-house", "four-of-a-kind", "little-straight", "big-straight", "choice", "yacht")  # fmt: skip


# ── the rules ────────────────────────────────────────────────────────────────
def points(dice: list[int], box: str) -> int:
    """What five dice give in a box of the card: the folk game's own scoring."""
    count = Counter(dice)
    if box in FACES:
        face = FACES.index(box) + 1
        return face * count[face]
    if box == "full-house":
        return sum(dice) if sorted(count.values()) == [2, 3] else 0
    if box == "four-of-a-kind":
        return next((4 * f for f, n in count.items() if n >= 4), 0)
    if box == "little-straight":
        return 30 if sorted(dice) == [1, 2, 3, 4, 5] else 0
    if box == "big-straight":
        return 30 if sorted(dice) == [2, 3, 4, 5, 6] else 0
    if box == "choice":
        return sum(dice)
    if box == "yacht":
        return 50 if len(count) == 1 else 0
    raise ValueError(f"{box} isn't a box on the card: {', '.join(BOXES)}")


def possible(box: str) -> set[int]:
    """Every score five dice can make in a box."""
    faces = range(1, 7)
    return {
        points([a, b, c, d, e], box)
        for a in faces
        for b in faces
        for c in faces
        for d in faces
        for e in faces
    }


class Game:
    """A game of Yacht as its rows say it went; ValueError at the first row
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
        self.cards: list[dict[str, int]] = [{} for _ in range(seats)]
        self.turn, self.round, self.throws, self.dice = 0, 1, 0, None
        self.over = False

    def total(self, seat: int) -> int:
        return sum(self.cards[seat].values())

    def wanted(self, kept: list[int]) -> str:
        """The dice the next throw throws, keeping these faces; ValueError if
        the rules don't allow that throw."""
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        if self.written:
            raise ValueError("this game is written a turn at a time: write BOX SCORE")
        if self.throws == THROWS:
            raise ValueError(
                f"{SEATS[self.turn]} has thrown {THROWS} times: score a box"
            )
        if any(type(f) is not int for f in kept):
            raise ValueError("a die kept is a face, 1 to 6")
        if self.throws == 0 and kept:
            raise ValueError("the first throw of a turn throws all five")
        if Counter(kept) - Counter(self.dice or []):
            have = " ".join(map(str, self.dice))
            raise ValueError(f"{' '.join(map(str, kept))} isn't kept from {have}")
        if len(kept) == FIVE:
            raise ValueError(
                "all five are kept, so there is nothing to throw: score a box"
            )
        return f"{FIVE - len(kept)}d6"

    def throw(self, kept: list[int], faces: list[int]) -> None:
        spec = self.wanted(kept)
        if len(faces) != FIVE - len(kept):
            raise ValueError(f"the throw is {spec}")
        self.dice, self.throws = [*kept, *faces], self.throws + 1

    def score(self, box: str) -> dict:
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        if self.written:
            raise ValueError("this game is written a turn at a time: write BOX SCORE")
        if self.throws == 0:
            raise ValueError(f"{SEATS[self.turn]} hasn't thrown yet")
        got = points(self.dice, box)
        if box in self.cards[self.turn]:
            raise ValueError(f"{SEATS[self.turn]}'s {box} is already written in")
        seat, dice = self.turn, self.dice
        self.cards[seat][box] = got
        said = {"seat": SEATS[seat], "round": self.round, "category": box, "dice": dice, "score": got, "total": self.total(seat)}  # fmt: skip
        self._next()
        return said

    def write(self, box: str, score: int) -> dict:
        """A turn written the paper way: the box and what was scored in it."""
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        if not self.written:
            raise ValueError("this game's dice are on the record: score BOX")
        can = possible(box)
        if box in self.cards[self.turn]:
            raise ValueError(f"{SEATS[self.turn]}'s {box} is already written in")
        if type(score) is not int or score not in can:
            raise ValueError(
                f"{score} isn't a score five dice can make in {box}: {', '.join(map(str, sorted(can)))}"
            )
        seat = self.turn
        self.cards[seat][box] = score
        said = {
            "seat": SEATS[seat],
            "round": self.round,
            "category": box,
            "score": score,
            "total": self.total(seat),
        }
        self._next()
        return said

    def _next(self) -> None:
        self.dice, self.throws = None, 0
        self.turn = (self.turn + 1) % self.seats
        if self.turn == 0:
            self.round += 1
        self.over = all(len(c) == len(BOXES) for c in self.cards)

    def result(self) -> str:
        if not self.over:
            return "on"
        totals = [self.total(s) for s in range(self.seats)]
        best = max(totals)
        first = [SEATS[s] for s in range(self.seats) if totals[s] == best]
        if self.seats == 1:
            return f"north finished on {best}"
        if len(first) > 1:
            return f"{' and '.join(first)} tied on {best}"
        rest = ", ".join(str(t) for t in sorted(totals, reverse=True)[1:])
        return f"{first[0]} won, {best} to {rest}"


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
    kept = r.get("kept")
    if type(kept) is not list:
        raise ValueError("a throw says the dice kept, a list")
    spec = g.wanted(kept)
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
            if r["kind"] == THROW:
                g.throw(
                    r["kept"] if type(r.get("kept")) is list else [], thrown(rows, r, g)
                )
                if (r.get("round"), r.get("throw"), r.get("dice")) != (
                    g.round,
                    g.throws,
                    g.dice,
                ):
                    raise ValueError(f"it is throw {g.throws} of round {g.round}: {' '.join(map(str, g.dice))}")  # fmt: skip
            elif r["kind"] == WRITE:
                said = g.write(r.get("category"), r.get("score"))
                if (
                    any(r.get(k) != v for k, v in said.items())
                    or r.get("result") != g.result()
                ):
                    raise ValueError(
                        f"that is round {said['round']}, {said['total']} in all, {g.result()}"
                    )
            else:
                said = g.score(r.get("category"))
                if (
                    any(r.get(k) != v for k, v in said.items())
                    or r.get("result") != g.result()
                ):
                    raise ValueError(f"the dice give {said['score']} in {said['category']}, {said['total']} in all, {g.result()}")  # fmt: skip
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
    box: Path,
    game_n: int,
    g: Game,
    kept: list[int],
    ts: str,
    said: list[int] | None = None,
) -> dict:
    """Throw the dice not kept, dice's own row, then the throw's row: thrown
    on the record, or said as the table threw them. The rules are asked
    first: a throw the game refuses is never thrown."""
    spec = g.wanted(kept)
    if (said is not None) != g.table:
        raise ValueError(
            f"this table throws its own dice: say them, --said FACES, {FIVE - len(kept)} of them"
            if g.table
            else "this game's dice are thrown on the record, not said"
        )
    if said is not None and len(said) != FIVE - len(kept):
        raise ValueError(f"the throw is {spec}: say {FIVE - len(kept)} faces")
    how = ["said", spec, ",".join(map(str, said))] if g.table else ["roll", spec]
    got = subprocess.run([sys.executable, str(DICE), "--box", str(box), *how, "--now", ts],
                         capture_output=True, text=True, check=False)  # fmt: skip
    rows, _ = kernel.read(box / "record.jsonl")
    if got.returncode != 0 or rows[-1].get("kind") != "roll":
        raise RuntimeError(
            "dice refused the throw: " + (got.stderr or got.stdout).strip()
        )
    seat = SEATS[g.turn]
    g.throw(kept, faces_of(rows[-1]))
    return kernel.append(box, ts, THROW, who=WHO, game=game_n, seat=seat, round=g.round, throw=g.throws,
                         kept=kept, roll=rows[-1]["n"], dice=g.dice)  # fmt: skip


def current(box: Path):
    rows, _ = kernel.read(box / "record.jsonl")
    gs = games(rows)
    return rows, (gs[-1] if gs else None), (replay(rows, gs[-1]) if gs else None)


def standing(g: Game) -> str:
    seat = SEATS[g.turn]
    if g.over:
        return f"the game is over: {g.result()}"
    if g.written:
        return f"round {g.round} of {len(BOXES)}, {seat} to write: write BOX SCORE"
    if g.dice is None:
        return (
            f"round {g.round} of {len(BOXES)}, {seat} to throw: roll --said F,F,F,F,F"
        )
    left = THROWS - g.throws
    more = (
        f"{left} throw{'s' if left != 1 else ''} left, or score a box"
        if left
        else "score a box"
    )
    return f"round {g.round} of {len(BOXES)}, {seat}: {' '.join(map(str, g.dice))}   ({more})"


def picture(g: Game) -> str:
    wide = max(len(b) for b in BOXES)
    out = [" " * wide + "".join(f"{SEATS[s]:>7}" for s in range(g.seats))]
    for b in BOXES:
        out.append(
            f"{b:<{wide}}"
            + "".join(f"{g.cards[s].get(b, '.'):>7}" for s in range(g.seats))
        )
    out.append(
        f"{'total':<{wide}}" + "".join(f"{g.total(s):>7}" for s in range(g.seats))
    )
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
        box, ts, OPEN, who=WHO, seats=g.seats, throws=g.how, boxes=list(BOXES)
    )
    if g.how == "record":
        try:
            throw_dice(box, op["n"], g, [], ts)
        except RuntimeError as e:
            return fail(str(e))
    print(
        f"new game at row {op['n']}, {g.seats} seat{'s' if g.seats != 1 else ''}{OWN[g.how]}\n{standing(g)}"
    )
    return kernel.ALIVE


def cmd_roll(box: Path, faces: list[str], said: str | None, ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    if not all(f in "123456" and len(f) == 1 for f in faces):
        return fail(f"{' '.join(faces)}: the dice kept are faces, like roll 6 6")
    told = None if said is None else [int(f) for f in said.split(",")]
    try:
        row = throw_dice(box, gm["open"]["n"], g, [int(f) for f in faces], ts, told)
    except (ValueError, RuntimeError) as e:
        return fail(str(e))
    print(f"{standing(g)}   (row {row['n']})")
    return kernel.ALIVE


def cmd_score(box: Path, name: str, ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    try:
        said = g.score(name)
    except ValueError as e:
        return fail(str(e))
    row = kernel.append(
        box, ts, SCORE, who=WHO, game=gm["open"]["n"], result=g.result(), **said
    )
    print(f"{said['seat']} writes {said['score']} in {said['category']}, {said['total']} in all   (row {row['n']})")  # fmt: skip
    if not g.over and g.how == "record":
        try:
            throw_dice(box, gm["open"]["n"], g, [], ts)
        except RuntimeError as e:
            return fail(str(e))
    print(standing(g))
    return kernel.ALIVE


def cmd_write(box: Path, name: str, score: str, ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    try:
        said = g.write(name, int(score) if score.isdigit() else score)
    except ValueError as e:
        return fail(str(e))
    row = kernel.append(
        box, ts, WRITE, who=WHO, game=gm["open"]["n"], result=g.result(), **said
    )
    print(f"{said['seat']} writes {said['score']} in {said['category']}, {said['total']} in all   (row {row['n']})\n{standing(g)}")  # fmt: skip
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
    print(f"{held} game{s} of yacht on the record; every one holds.")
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
        or (verb == "roll" and len(args) <= FIVE + 1 and said != "")
        or (verb == "score" and len(args) == 2 and said is None)
        or (verb == "write" and len(args) == 3 and said is None)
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
        return cmd_write(box, args[1], args[2], ts)
    if verb == "roll":
        return cmd_roll(box, args[1:], said, ts)
    return cmd_score(box, args[1], ts)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
