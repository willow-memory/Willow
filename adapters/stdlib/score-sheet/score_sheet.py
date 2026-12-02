"""score_sheet.py: a game's score kept the paper way, on a card the table wrote and sealed. Python 3.9+.

    python adapters/stdlib/score-sheet/score_sheet.py --box DIR card NAME
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR new NAME [SEATS]
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR write BOX SCORE
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR show
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR check

The game is played at the table with its own pieces; this keeps the
score. It knows no game. What it keeps to is a card: a section of a page
in your folder, sealed as a rule (the rules add-on), that says what each
box of the card can hold:

    ## Five dice
    - ones: 0 to 5
    - sixes: 0 to 30 by 6
    - a pair of pairs: 0, or 10 to 26
    - the lot: 0 or 50
    - extra: 100 (any number of times)
    - top bonus: 35 when ones and sixes make 20

A line is a box's name, a colon, and the scores it takes: numbers, or a
run of them (`5 to 30`, `0 to 30 by 6`), with commas or "or" between.
`(any number of times)` makes a box one written as often as it comes up;
every other box is written once. A bonus is points the sheet adds by
itself when the boxes it names make its mark. Any other line of the
section is the table's own words and is left alone.

`card NAME` reads the sealed card back as the sheet understands it,
before a game is begun on it. `new NAME` opens a game on it for one to
eight seats (two unless said), and the card as read goes into the game's
first row, so a card sealed anew later changes no game already begun.
`write BOX SCORE` is a turn, the seat whose turn it is writing one box.
When every write-once box of every seat is full, the most points wins.

`check` plays every game on the record again from its first row: every
turn the seat whose turn it was, a box of the card, empty if it is
written once, holding a score the card allows, and the adding right. The
first that isn't is named.

Exit codes, the kernel's: 0 done, or every game holds; 2 refused; 42 the
card isn't sealed yet, and waits on you.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "rules"))
import rules  # noqa: E402
import kernel  # noqa: E402

OPEN, WRITE = "score-sheet-open", "score-sheet-write"
KINDS = (OPEN, WRITE)
WHO = "score-sheet"
SEATS = (
    "north",
    "east",
    "south",
    "west",
    "northeast",
    "southeast",
    "southwest",
    "northwest",
)
MOST = 10_000_000  # no score or run of scores is past this
_ITEM = re.compile(r"\s*[-*+]\s+(.+?)\s*:\s*(.+?)\s*")
_OFTEN = re.compile(r"\s*\(\s*any number of times\s*\)\s*$", re.I)
_BONUS = re.compile(r"(\d+)\s+when\s+(.+?)\s+makes?\s+(\d+)", re.I)
_RUN = re.compile(r"(\d+)\s+to\s+(\d+)(?:\s+by\s+(\d+))?", re.I)


# ── the card ─────────────────────────────────────────────────────────────────
def named(text: str) -> str:
    """A box's name as it is typed and kept: its words, a dash between."""
    return "-".join(kernel.words(text))


def takes(spec: str) -> list[int]:
    """The scores a box takes, from how its card writes them."""
    out: set[int] = set()
    for part in re.split(r"\s*,\s*(?:or\s+)?|\s+or\s+", spec.strip()):
        run = _RUN.fullmatch(part)
        if run:
            a, b, step = int(run.group(1)), int(run.group(2)), int(run.group(3) or 1)
            if not (a <= b <= MOST and step >= 1):
                raise ValueError(
                    f"{part}: a run goes up, by 1 or more, and not past {MOST}"
                )
            if (b - a) // step > 10_000:
                raise ValueError(f"{part}: a run is 10,000 scores at most")
            out.update(range(a, b + 1, step))
        elif part.isdigit() and int(part) <= MOST:
            out.add(int(part))
        else:
            raise ValueError(
                f"{part or spec}: a score is a number, or a run of them like 5 to 30 or 0 to 30 by 6"
            )
    return sorted(out)


def read_card(text: str) -> dict:
    """{"boxes": [{name, takes, often}], "bonuses": [{name, points, of, mark}]}
    from a card's section; ValueError naming the line that isn't one."""
    boxes, bonuses, seen = [], [], set()
    for raw in text.splitlines():
        m = _ITEM.fullmatch(raw)
        if not m:
            continue
        name, spec = named(m.group(1)), m.group(2)
        if not name or name in seen:
            raise ValueError(f"{m.group(1)}: a box has a name, and no two the same")
        seen.add(name)
        bonus = _BONUS.fullmatch(spec)
        try:
            if bonus:
                of = [
                    named(b)
                    for b in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", bonus.group(2))
                ]
                bonuses.append(
                    {
                        "name": name,
                        "points": int(bonus.group(1)),
                        "of": of,
                        "mark": int(bonus.group(3)),
                    }
                )
            else:
                often = bool(_OFTEN.search(spec))
                boxes.append(
                    {"name": name, "takes": takes(_OFTEN.sub("", spec)), "often": often}
                )
        except ValueError as e:
            raise ValueError(f"{m.group(1)}: {e}") from None
    return held({"boxes": boxes, "bonuses": bonuses})


def held(card) -> dict:
    """A card as a game's first row keeps it, or ValueError: boxes to write,
    one at least written once, and every bonus of boxes the card has."""
    ok = (
        type(card) is dict
        and set(card) == {"boxes", "bonuses"}
        and type(card["boxes"]) is list
        and type(card["bonuses"]) is list
        and all(
            type(b) is dict
            and set(b) == {"name", "takes", "often"}
            and type(b["name"]) is str
            and b["name"] == named(b["name"]) != ""
            and type(b["often"]) is bool
            and type(b["takes"]) is list
            and b["takes"]
            and all(type(s) is int and 0 <= s <= MOST for s in b["takes"])
            for b in card["boxes"]
        )
        and all(
            type(b) is dict
            and set(b) == {"name", "points", "of", "mark"}
            and type(b["name"]) is str
            and type(b["points"]) is int
            and type(b["mark"]) is int
            and type(b["of"]) is list
            and b["of"]
            for b in card["bonuses"]
        )
    )
    if not ok:
        raise ValueError(
            "its card isn't one: boxes with the scores each takes, and bonuses"
        )
    names = [b["name"] for b in card["boxes"]]
    if len(set(names)) != len(names) or any(
        b["name"] in names for b in card["bonuses"]
    ):
        raise ValueError("its card names a box twice")
    if not any(not b["often"] for b in card["boxes"]):
        raise ValueError("a card has a box written once, so a game on it ends")
    for b in card["bonuses"]:
        for of in b["of"]:
            if of not in names:
                raise ValueError(
                    f"{b['name']} counts {of}, and the card has no such box"
                )
    return card


def sealed_card(
    box: Path, rows: list[dict], name: str
) -> tuple[dict | None, str | None]:
    """(the card sealed under this name, its proposal) or (None, why not)."""
    key = kernel.bite_key(rules.ASK.format(name))
    mine = [p for p in rules.proposals(box, rows) if p["bite_key"] == key]
    if not mine:
        return (
            None,
            f"no rule named {name} is proposed: write the card in your folder, then rules.py propose FILE",
        )
    good = [p for p in mine if p["sealed"]]
    if not good:
        return (
            None,
            f"the card {name} waits on your seal: python kernel.py seal --box {box} {mine[-1]['subject']}",
        )
    return good[-1], None


# ── a game ───────────────────────────────────────────────────────────────────
class Game:
    """A game on a card as its rows say it went; ValueError at the first row
    the card doesn't allow."""

    def __init__(self, card: dict, seats: int = 2):
        if not (type(seats) is int and 1 <= seats <= len(SEATS)):
            raise ValueError(f"a game seats 1 to {len(SEATS)}")
        self.card, self.seats = held(card), seats
        self.boxes = {b["name"]: b for b in card["boxes"]}
        self.once = [b["name"] for b in card["boxes"] if not b["often"]]
        self.sheets: list[dict[str, list[int]]] = [{} for _ in range(seats)]
        self.turn, self.round, self.over = 0, 1, False

    def bonuses(self, seat: int) -> dict[str, int]:
        """The bonuses a seat has made, by name."""
        sheet = self.sheets[seat]
        return {b["name"]: b["points"] for b in self.card["bonuses"]
                if sum(sum(sheet.get(of, [])) for of in b["of"]) >= b["mark"]}  # fmt: skip

    def total(self, seat: int) -> int:
        return sum(sum(v) for v in self.sheets[seat].values()) + sum(
            self.bonuses(seat).values()
        )

    def write(self, name: str, score: int) -> dict:
        if self.over:
            raise ValueError(f"the game is over ({self.result()})")
        box = self.boxes.get(name) if type(name) is str else None
        if box is None:
            raise ValueError(f"{name} isn't a box on the card: {', '.join(self.boxes)}")
        seat = self.turn
        if not box["often"] and name in self.sheets[seat]:
            raise ValueError(f"{SEATS[seat]}'s {name} is already written in")
        if type(score) is not int or score not in box["takes"]:
            raise ValueError(
                f"{score} isn't a score {name} takes: {spoken(box['takes'])}"
            )
        before = set(self.bonuses(seat))
        self.sheets[seat].setdefault(name, []).append(score)
        made = sorted(set(self.bonuses(seat)) - before)
        said = {
            "seat": SEATS[seat],
            "round": self.round,
            "into": name,
            "score": score,
            "made": made,
            "total": self.total(seat),
        }
        self.turn = (seat + 1) % self.seats
        if self.turn == 0:
            self.round += 1
        self.over = all(all(b in s for b in self.once) for s in self.sheets)
        return said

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
        return f"{first[0]} won, {best} to {', '.join(str(t) for t in sorted(totals, reverse=True)[1:])}"


def spoken(scores: list[int]) -> str:
    """Scores said the way a card writes them: runs as runs."""
    out, i = [], 0
    while i < len(scores):
        j = i
        step = scores[i + 1] - scores[i] if i + 1 < len(scores) else 0
        while step and j + 1 < len(scores) and scores[j + 1] - scores[j] == step:
            j += 1
        if j - i >= 2:
            out.append(
                f"{scores[i]} to {scores[j]}" + (f" by {step}" if step != 1 else "")
            )
            i = j + 1
        else:
            out.append(str(scores[i]))
            i += 1
    return ", ".join(out)


def games(rows: list[dict]) -> list[dict]:
    out: dict[int, dict] = {}
    for r in rows:
        if r["kind"] == OPEN:
            out[r["n"]] = {"open": r, "rows": []}
        elif r["kind"] in KINDS and r.get("game") in out:
            out[r["game"]]["rows"].append(r)
    return list(out.values())


def replay(game: dict) -> Game:
    """The game its rows make, or ValueError naming the first row that isn't."""
    try:
        g = Game(game["open"].get("card"), game["open"].get("seats"))
    except ValueError as e:
        raise ValueError(f"row {game['open']['n']}: {e}") from None
    for r in game["rows"]:
        where = f"row {r['n']} (game {game['open']['n']})"
        try:
            if r.get("seat") != SEATS[g.turn] and not g.over:
                raise ValueError(f"it is {SEATS[g.turn]}'s turn")
            said = g.write(r.get("into"), r.get("score"))
            if (
                any(r.get(k) != v for k, v in said.items())
                or r.get("result") != g.result()
            ):
                made = f", {' and '.join(said['made'])} made" if said["made"] else ""
                raise ValueError(
                    f"that is round {said['round']}{made}, {said['total']} in all, {g.result()}"
                )
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"{where}: {e}") from None
    return g


def check(rows: list[dict]) -> tuple[int, str | None]:
    held_, opened = 0, set()
    for r in rows:
        if r["kind"] == OPEN:
            opened.add(r["n"])
        elif r["kind"] in KINDS and r.get("game") not in opened:
            return held_, f"row {r['n']}: its game isn't a game opened before it"
    for g in games(rows):
        try:
            replay(g)
        except ValueError as e:
            return held_, str(e)
        held_ += 1
    return held_, None


# ── the commands ─────────────────────────────────────────────────────────────
def fail(why: str, code: int = kernel.REFUSED) -> int:
    print(
        f"{'refused' if code == kernel.REFUSED else 'waiting'}: {why}",
        file=sys.stderr if code == kernel.REFUSED else sys.stdout,
    )
    return code


def current(box: Path):
    rows, _ = kernel.read(box / "record.jsonl")
    gs = games(rows)
    return rows, (gs[-1] if gs else None), (replay(gs[-1]) if gs else None)


def standing(g: Game, name: str) -> str:
    if g.over:
        return f"the game is over: {g.result()}"
    return f"{name}, round {g.round}, {SEATS[g.turn]} to write: write BOX SCORE"


def said_card(card: dict) -> str:
    wide = max(len(b["name"]) for b in [*card["boxes"], *card["bonuses"]])
    out = [
        f"{b['name']:<{wide}}  {spoken(b['takes'])}{'   (any number of times)' if b['often'] else ''}"
        for b in card["boxes"]
    ]
    out += [
        f"{b['name']:<{wide}}  {b['points']} when {', '.join(b['of'])} make {b['mark']}"
        for b in card["bonuses"]
    ]
    return "\n".join(out)


def picture(g: Game, name: str) -> str:
    rows_ = [*g.boxes, *(b["name"] for b in g.card["bonuses"])]
    wide = max(len(n) for n in [*rows_, "total"])
    col = max(7, *(len(SEATS[s]) + 2 for s in range(g.seats)))
    out = [" " * wide + "".join(f"{SEATS[s]:>{col}}" for s in range(g.seats))]
    for b in g.boxes:
        cells = [
            "+".join(map(str, g.sheets[s][b])) if b in g.sheets[s] else "."
            for s in range(g.seats)
        ]
        out.append(f"{b:<{wide}}" + "".join(f"{c:>{col}}" for c in cells))
    for b in g.card["bonuses"]:
        out.append(
            f"{b['name']:<{wide}}"
            + "".join(
                f"{g.bonuses(s).get(b['name'], '.'):>{col}}" for s in range(g.seats)
            )
        )
    out.append(
        f"{'total':<{wide}}" + "".join(f"{g.total(s):>{col}}" for s in range(g.seats))
    )
    return "\n".join(out) + "\n\n" + standing(g, name)


def the_card(box: Path, rows: list[dict], name: str):
    """(card, proposal, None) or (None, None, the exit code after saying why)."""
    prop, why = sealed_card(box, rows, name)
    if prop is None:
        return None, None, fail(why, kernel.ESCALATE)
    try:
        return read_card(prop["data"]), prop, None
    except ValueError as e:
        return None, None, fail(f"the card {name} as sealed: {e}")


def cmd_card(box: Path, rows: list[dict], name: str) -> int:
    card, _, code = the_card(box, rows, name)
    if card is None:
        return code
    print(said_card(card))
    return kernel.ALIVE


def cmd_new(box: Path, name: str, seats: str, ts: str) -> int:
    rows, gm, g = current(box)
    if gm is not None and not g.over:
        return fail(f"the game opened at row {gm['open']['n']} isn't over")
    card, prop, code = the_card(box, rows, name)
    if card is None:
        return code
    try:
        g = Game(card, int(seats) if seats.isdigit() else None)
    except ValueError as e:
        return fail(f"{seats} seats: {e}")
    op = kernel.append(
        box,
        ts,
        OPEN,
        who=WHO,
        name=name,
        rule=prop["subject"],
        seats=g.seats,
        card=card,
    )
    print(
        f"new game of {name} at row {op['n']}, {g.seats} seat{'s' if g.seats != 1 else ''}\n{standing(g, name)}"
    )
    return kernel.ALIVE


def cmd_write(box: Path, name: str, score: str, ts: str) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    try:
        said = g.write(named(name), int(score) if score.isdigit() else score)
    except ValueError as e:
        return fail(str(e))
    row = kernel.append(
        box, ts, WRITE, who=WHO, game=gm["open"]["n"], result=g.result(), **said
    )
    made = "".join(f", and makes {m}" for m in said["made"])
    print(
        f"{said['seat']} writes {said['score']} in {said['into']}{made}: {said['total']} in all   (row {row['n']})\n{standing(g, gm['open']['name'])}"
    )
    return kernel.ALIVE


def cmd_show(box: Path) -> int:
    _, gm, g = current(box)
    if gm is None:
        return fail("no game is open: start one with new")
    print(picture(g, gm["open"]["name"]))
    return kernel.ALIVE


def cmd_check(box: Path) -> int:
    rows, _ = kernel.read(box / "record.jsonl")
    n, why = check(rows)
    s = "s" if n != 1 else ""
    if why:
        return fail(f"{why} ({n} game{s} before it held)")
    print(f"{n} game{s} kept on a card on the record; every one holds.")
    return kernel.ALIVE


def main(argv: list[str]) -> int:
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--now"):
            opts[a] = next(it, "")
        else:
            args.append(a)
    verb = args[0] if args else ""
    shape = (
        (verb in ("show", "check") and len(args) == 1)
        or (verb == "card" and len(args) == 2)
        or (verb == "new" and 2 <= len(args) <= 3)
        or (verb == "write" and len(args) == 3)
    )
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
    if verb == "card":
        return cmd_card(box, rows, args[1])
    ts = opts.get("--now") or kernel.now()
    if verb == "new":
        return cmd_new(box, args[1], args[2] if len(args) == 3 else "2", ts)
    return cmd_write(box, args[1], args[2], ts)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
