"""play_wumpus.py: Hunt the Wumpus in a cave of twenty rooms, played on the record. Python 3.9+.

    python adapters/stdlib/play-wumpus/play_wumpus.py --box DIR play [--seed TEXT]
        [--moves m5,s4-8,...] [--now TS]
    python adapters/stdlib/play-wumpus/play_wumpus.py --box DIR check

The cave is a dodecahedron: twenty rooms, three tunnels out of each. A wumpus
sleeps in one, two rooms hold bottomless pits, two hold giant bats, and you
start in a sixth. You can't see any of them, only smell, feel and hear them
from the next room over: a wumpus is smelt, a pit is felt as a draught, bats
are heard. You have five arrows.

`play` draws the cave from willow-bot's seeded stream, `sha256-stream/v1`,
seeded by --seed or, without one, by the record's tip, so no one picks it.
--moves are what you do, in order, separated by commas:

    m5        walk to room 5, which must be down a tunnel from where you are
    s4-8-12   shoot an arrow through up to five rooms, in order: it follows
              the tunnels, and where the next room isn't down a tunnel from
              it, it goes down one at random

Walking into the wumpus wakes it: three times in four it hurries off down a
tunnel, otherwise it eats you. A pit ends the game, and bats carry you to
another room at random, which may be a worse one. An arrow that finds the
wumpus wins; one that finds you ends the game; one that misses wakes the
wumpus, which three times in four moves to a next room, and eats you if that
is yours. Out of arrows, you lose. A move after the end is refused.

It prints what you are told and writes one `play-wumpus` row through the
kernel's own append: the seed, the moves, what each move told, and how it
ended (won, lost or open). Where the hazards are is never written; it is
what the seed gives. `check` plays every game on the record again from its
own seed and the first that doesn't tell the same is named.

Exit codes, the kernel's: 0 played, or every game holds; 2 refused: a move it
can't use, a record that doesn't verify, or a game that doesn't hold.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

KIND = "wumpus"
GENERATOR = "sha256-stream/v1"
ARROWS, MAX_MOVES, MAX_SHOT = 5, 200, 5
WALK = re.compile(r"^m([0-9]+)$")
SHOOT = re.compile(r"^s([0-9]+(?:-[0-9]+){0,4})$")

# The dodecahedron: the room each tunnel from a room comes out in.
CAVE = {
    1: (2, 5, 8), 2: (1, 3, 10), 3: (2, 4, 12), 4: (3, 5, 14), 5: (1, 4, 6),
    6: (5, 7, 15), 7: (6, 8, 17), 8: (1, 7, 9), 9: (8, 10, 18), 10: (2, 9, 11),
    11: (10, 12, 19), 12: (3, 11, 13), 13: (12, 14, 20), 14: (4, 13, 15),
    15: (6, 14, 16), 16: (15, 17, 20), 17: (7, 16, 18), 18: (9, 17, 19),
    19: (11, 18, 20), 20: (13, 16, 19),
}  # fmt: skip


class Stream:
    """willow-bot's onescript/stream.py Stream (see the play-dice add-on)."""

    def __init__(self, seed: bytes):
        self.seed, self.n = seed, 0

    def u32(self) -> int:
        d = hashlib.sha256(self.seed + self.n.to_bytes(8, "big")).digest()
        self.n += 1
        return int.from_bytes(d[:4], "big")

    def below(self, k: int) -> int:
        cap = (1 << 32) - (1 << 32) % k
        while (x := self.u32()) >= cap:
            pass
        return x % k

    def pick(self, items):
        return items[self.below(len(items))]

    def shuffled(self, items) -> list:
        out = list(items)
        for i in range(len(out) - 1, 0, -1):  # Fisher-Yates, drawn from the stream
            j = self.below(i + 1)
            out[i], out[j] = out[j], out[i]
        return out


def seed_of(text: str) -> bytes:
    return hashlib.sha256(text.encode()).digest()


def cave(seed: bytes) -> tuple[dict, Stream]:
    """The six rooms the seed gives, all different, and the stream left to play on."""
    rng = Stream(seed)
    you, wumpus, p1, p2, b1, b2 = rng.shuffled(CAVE)[:6]
    return {"you": you, "wumpus": wumpus, "pits": [p1, p2], "bats": [b1, b2],
            "arrows": ARROWS, "status": "open"}, rng  # fmt: skip


def sense(st: dict) -> list[str]:
    near = CAVE[st["you"]]
    told = [f"You are in room {st['you']}. Tunnels lead to "
            f"{', '.join(map(str, near[:-1]))} and {near[-1]}."]  # fmt: skip
    if st["wumpus"] in near:
        told.append("You smell a wumpus.")
    if any(p in near for p in st["pits"]):
        told.append("You feel a draught.")
    if any(b in near for b in st["bats"]):
        told.append("You hear bats.")
    return told


def end(st: dict, status: str, told: list[str], line: str) -> None:
    st["status"] = status
    told.append(line)


def enter(st: dict, rng: Stream, told: list[str]) -> None:
    """You're in st['you'] now: the wumpus, a pit and the bats have their say."""
    while True:
        room = st["you"]
        if room == st["wumpus"]:
            if rng.below(4) < 3:
                st["wumpus"] = rng.pick(CAVE[room])
                told.append("You bump the wumpus. It hurries off down a tunnel.")
            else:
                return end(st, "lost", told, "You bump the wumpus and it eats you.")
        if room in st["pits"]:
            return end(st, "lost", told, "You fall into a bottomless pit.")
        if room in st["bats"]:
            st["you"] = rng.below(len(CAVE)) + 1
            told.append(f"Giant bats carry you off to room {st['you']}.")
            continue
        return


def shoot(st: dict, rng: Stream, rooms: list[int], told: list[str]) -> None:
    st["arrows"] -= 1
    at = st["you"]
    for room in rooms:
        if room in CAVE[at]:
            at = room
        else:
            at = rng.pick(CAVE[at])
            told.append("The arrow strays down a tunnel of its own.")
        if at == st["wumpus"]:
            return end(st, "won", told, "The arrow finds the wumpus. You win!")
        if at == st["you"]:
            return end(st, "lost", told, "The arrow comes back and finds you.")
    told.append("The arrow clatters against rock and finds nothing.")
    if rng.below(4) < 3:
        st["wumpus"] = rng.pick(CAVE[st["wumpus"]])
        told.append("Far off, something big moves.")
        if st["wumpus"] == st["you"]:
            return end(st, "lost", told, "The wumpus comes in and eats you.")
    if st["arrows"] == 0:
        end(st, "lost", told, "You have no arrows left.")


def act(st: dict, rng: Stream, move: str) -> list[str]:
    told: list[str] = []
    walk, shot = WALK.match(move), SHOOT.match(move)
    if walk:
        room = int(walk.group(1))
        if room not in CAVE[st["you"]]:
            raise ValueError(
                f"{move}: room {room} isn't down a tunnel from room {st['you']}"
            )
        st["you"] = room
        told.append(f"You walk to room {room}.")
        enter(st, rng, told)
    elif shot:
        rooms = [int(r) for r in shot.group(1).split("-")]
        if not all(1 <= r <= len(CAVE) for r in rooms):
            raise ValueError(f"{move}: there are rooms 1 to {len(CAVE)}")
        if any(a == b for a, b in zip(rooms, rooms[2:])):
            raise ValueError(f"{move}: an arrow can't turn straight back")
        shoot(st, rng, rooms, told)
    else:
        raise ValueError(
            f"{move!r} isn't a move: m5 walks to room 5, s4-8 shoots through rooms 4 and 8"
        )
    if st["status"] == "open":
        told.extend(sense(st))
    return told


def game(seed: bytes, moves: list[str]) -> dict:
    """Play `moves` on the cave `seed` gives: what each told, the arrows left, how it ended."""
    if len(moves) > MAX_MOVES:
        raise ValueError(f"at most {MAX_MOVES} moves a game")
    st, rng = cave(seed)
    opening, told = sense(st), []
    for m in moves:
        if st["status"] != "open":
            raise ValueError(f"{m}: the game is already over; no more moves")
        told.append(act(st, rng, m))
    return {"generator": GENERATOR, "opening": opening, "moves": list(moves),
            "told": told, "arrows": st["arrows"], "room": st["you"],
            "status": st["status"]}  # fmt: skip


def transcript(g: dict) -> str:
    out = list(g["opening"])
    for m, told in zip(g["moves"], g["told"]):
        out += ["", f"> {m}", *told]
    return "\n".join(out)


def check(rows: list[dict]) -> tuple[int, str | None]:
    """(how many games hold, why the first that doesn't fails, or None)."""
    held = 0
    for r in rows:
        if r["kind"] != KIND:
            continue
        before = rows[r["n"] - 1]["hash"] if r["n"] else kernel.GENESIS
        if r.get("by") == "tip" and r.get("seed") != before:
            return held, f"row {r['n']}: its seed isn't the hash of the row before it"
        try:
            again = game(seed_of(r["seed"]), r["moves"])
        except (ValueError, KeyError, TypeError) as e:
            return held, f"row {r['n']}: {e}"
        for key in ("opening", "told", "arrows", "room", "status"):
            if again[key] != r.get(key):
                return held, f"row {r['n']}: its {key} isn't what its seed gives"
        held += 1
    return held, None


def main(argv: list[str]) -> int:
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--now", "--seed", "--moves"):
            opts[a] = next(it, "")
        else:
            args.append(a)
    if not opts.get("--box") or args not in (["play"], ["check"]):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        print(
            "refused: the record doesn't verify:", *breaks, sep="\n  ", file=sys.stderr
        )
        return kernel.REFUSED
    if args == ["check"]:
        held, why = check(rows)
        if why:
            print(f"refused: {why} ({held} before it held)", file=sys.stderr)
            return kernel.REFUSED
        print(f"{held} game{'s' if held != 1 else ''} on the record; every one holds.")
        return kernel.ALIVE
    by = "given" if opts.get("--seed") else "tip"
    text = opts.get("--seed") or (rows[-1]["hash"] if rows else kernel.GENESIS)
    try:
        moves = [m for m in opts.get("--moves", "").split(",") if m]
        g = game(seed_of(text), moves)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return kernel.REFUSED
    row = kernel.append(
        box,
        opts.get("--now") or kernel.now(),
        KIND,
        who="wumpus",
        seed=text,
        by=by,
        **g,
    )
    print(transcript(g))
    left = f"{g['arrows']} arrow{'s' if g['arrows'] != 1 else ''} left"
    print(f"\n{g['status']}: {left}   (row {row['n']})")
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
