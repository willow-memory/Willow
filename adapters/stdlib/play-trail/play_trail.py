"""play_trail.py: a wagon trip west, 2000 miles on the record. Python 3.9+.

    python adapters/stdlib/play-trail/play_trail.py --box DIR play [--seed TEXT]
        [--moves buy/oxen=4+food=800,go,hunt,...] [--now TS]
    python adapters/stdlib/play-trail/play_trail.py --box DIR check

You leave Independence on 1 March with five in the party, $800, and 2000
miles to the Willamette Valley. Snow closes the trail on 1 December. Your
moves, in order, separated by commas:

    buy/oxen=4+food=800   buy at the store: here, or a fort; things are
                          oxen, food (lb), ammo (rounds), parts, medicine,
                          and a fort asks a quarter more than Independence
    go/PACE/RATIONS       travel for up to 14 days, or to the next landmark;
                          PACE is steady, strenuous or grueling and RATIONS
                          filling, meager or bare (`go` alone: steady, filling)
    rest/RATIONS          three days without travel, to mend
    hunt                  a day's hunt with up to ten rounds
    ford, ferry, wait     at a river, the one thing you may do: ford it, pay
                          for the ferry ($20), or wait a day for the river to change

`play` draws the party's names and every chance of the road (sickness, a
broken wheel, a dead ox, a storm, a thief, a river's depth, the hunt) from
willow-bot's seeded stream, `sha256-stream/v1`, seeded by --seed or, without
one, by the record's tip, so no one picks it. It prints what you are told and
writes one `play-trail` row through the kernel's own append: the seed, the
moves, what each told, and how it ended: won at the Willamette Valley, lost
(the leader or the whole party dead, snowed in, or stranded with no oxen), or
open. A move after the end is refused. `check` plays every game on the record
again from its own seed and the first that doesn't tell the same is named.

The trail's rules are this add-on's own; nothing is taken from any game's
code, and the landmarks are the route's places.

Exit codes, the kernel's: 0 played, or every game holds; 2 refused: a move it
can't use, a record that doesn't verify, or a game that doesn't hold.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

KIND = "trail"
GENERATOR = "sha256-stream/v1"
MAX_MOVES, GOAL, SNOW, LEG = 300, 2000, 275, 14  # SNOW: days from 1 March
CASH, PARTY, FERRY = 80000, 5, 2000  # in cents
PRICES = {"oxen": 3000, "food": 20, "ammo": 20, "parts": 1000, "medicine": 1200}
PACES = {"steady": 10, "strenuous": 13, "grueling": 16}  # tenths of the day's miles
RATIONS = {"filling": 3, "meager": 2, "bare": 1}  # lb a person a day
NAMES = ("Ada", "Ben", "Clara", "Dev", "Eli", "Fay", "Gus", "Hana", "Ira", "Jo")
MONTHS = (("March", 31), ("April", 30), ("May", 31), ("June", 30), ("July", 31),
          ("August", 31), ("September", 30), ("October", 31), ("November", 30),
          ("December", 31))  # fmt: skip
# (mile, name, what it is): a river must be crossed, a fort has a store.
LANDMARKS = (
    (102, "the Kansas River", "river"), (185, "the Big Blue River", "river"),
    (304, "Fort Kearney", "fort"), (554, "Chimney Rock", "sight"),
    (640, "Fort Laramie", "fort"), (830, "Independence Rock", "sight"),
    (932, "South Pass", "sight"), (989, "Fort Bridger", "fort"),
    (1224, "Fort Hall", "fort"), (1395, "the Snake River", "river"),
    (1534, "Fort Boise", "fort"), (1800, "The Dalles", "sight"),
    (GOAL, "the Willamette Valley", "end"),
)  # fmt: skip
STORES = {m for m, _, kind in LANDMARKS if kind == "fort"} | {0}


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


def money(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"


def date(day: int) -> str:
    for month, days in MONTHS[:-1]:
        if day < days:
            return f"{month} {day + 1}"
        day -= days
    return f"{MONTHS[-1][0]} {day + 1}"


def start(seed: bytes) -> tuple[dict, Stream]:
    rng = Stream(seed)
    names = rng.shuffled(NAMES)[:PARTY]
    return {"day": 0, "miles": 0, "next": 0, "river": None, "status": "open",
            "cash": CASH, "food": 0, "ammo": 0, "oxen": 0, "parts": 0, "medicine": 0,
            "people": [{"name": n, "alive": True, "ill": False} for n in names]}, rng  # fmt: skip


def alive(st: dict) -> list[dict]:
    return [p for p in st["people"] if p["alive"]]


def at_store(st: dict) -> bool:
    return st["miles"] in STORES


def report(st: dict) -> list[str]:
    party = ", ".join(
        p["name"] + (" (ill)" if p["ill"] else "") for p in alive(st)
    )  # fmt: skip
    return [
        f"{date(st['day'])}: mile {st['miles']} of {GOAL}. Food {st['food']} lb, "
        f"ammo {st['ammo']}, oxen {st['oxen']}, parts {st['parts']}, "
        f"medicine {st['medicine']}, cash {money(st['cash'])}.",
        f"Party: {party}.",
    ]


def end(st: dict, status: str, told: list[str], line: str) -> None:
    st["status"] = status
    told.append(line)


def die(st: dict, person: dict, told: list[str], how: str) -> None:
    person["alive"], person["ill"] = False, False
    told.append(f"{person['name']} {how}.")
    if person is st["people"][0]:
        end(st, "lost", told, "The leader is dead; the party turns back.")
    elif not alive(st):
        end(st, "lost", told, "Nobody is left.")


def day(
    st: dict, rng: Stream, told: list[str], pace: str, ration: str, travel: bool
) -> int:
    """One day on the road: eaten, fallen ill, mended, and the miles made."""
    people = alive(st)
    need = len(people) * RATIONS[ration]
    if st["food"] >= need:
        st["food"] -= need
    else:
        st["food"] = 0
        told.append("There is not enough to eat.")
        if rng.below(100) < 15:
            die(st, rng.pick(people), told, "starves")
    pace_i, ration_i = list(PACES).index(pace), list(RATIONS).index(ration)
    for p in alive(st):
        if p["ill"]:
            if st["medicine"] > 0:
                st["medicine"] -= 1
                if rng.below(100) < 80:
                    p["ill"] = False
                    told.append(f"Medicine cures {p['name']}.")
                else:
                    told.append(f"Medicine doesn't take hold in {p['name']}.")
            else:
                r = rng.below(100)
                if r < 5 + 4 * (ration == "bare"):
                    die(st, p, told, "dies of the fever")
                elif r < 20:
                    p["ill"] = False
                    told.append(f"{p['name']} is well again.")
        elif rng.below(1000) < 8 + 6 * pace_i + 8 * ration_i:
            p["ill"] = True
            told.append(f"{p['name']} falls ill.")
    miles = 3 * min(st["oxen"], 5) * PACES[pace] // 10
    if travel:
        if rng.below(100) < 3:
            if st["parts"] > 0:
                st["parts"] -= 1
                told.append("A wheel breaks; you fit a spare part.")
            else:
                miles = 0
                told.append("A wheel breaks and you've no spare; the day is lost.")
        if rng.below(200) < 2 and st["oxen"] > 0:
            st["oxen"] -= 1
            told.append("An ox dies.")
        if rng.below(100) < 8:
            miles //= 2
            told.append("A storm slows the wagon.")
        if rng.below(200) < 1:
            lost = st["food"] // 5
            st["food"] -= lost
            told.append(f"Thieves take {lost} lb of food in the night.")
    st["day"] += 1
    if st["status"] == "open" and st["day"] >= SNOW:
        end(st, "lost", told, "Snow closes the trail; you winter where you are.")
    return miles if travel else 0


def arrive(st: dict, rng: Stream, told: list[str]) -> bool:
    """At a landmark: does the day's travel stop here?"""
    mile, name, kind = LANDMARKS[st["next"]]
    if kind == "end":
        st["next"] += 1
        left = len(alive(st))
        end(st, "won", told, f"You reach {name} on {date(st['day'])} with {left} of "
            f"{PARTY} alive. You win!")  # fmt: skip
        return True
    if kind == "river":
        st["river"] = 2 + rng.below(6)
        told.append(f"You reach {name}. It is {st['river']} feet deep.")
        return True
    st["next"] += 1
    if kind == "fort":
        told.append(f"You reach {name}. Its store is open.")
    else:
        told.append(f"You pass {name}.")
    return kind == "fort"


def travel(st: dict, rng: Stream, told: list[str], pace: str, ration: str) -> None:
    if st["oxen"] == 0:
        raise ValueError("go: there are no oxen to pull the wagon")
    for _ in range(LEG):
        made = day(st, rng, told, pace, ration, True)
        st["miles"] += made
        stop = False
        if st["status"] == "open" and st["miles"] >= LANDMARKS[st["next"]][0]:
            st["miles"] = LANDMARKS[st["next"]][0]
            stop = arrive(st, rng, told)
        if stop or st["status"] != "open" or st["oxen"] == 0:
            return


def cross(st: dict, rng: Stream, told: list[str], how: str) -> None:
    depth = st["river"]
    if how == "wait":
        day(st, rng, told, "steady", "filling", False)
        st["river"] = 2 + rng.below(6)
        told.append(f"A day later the river is {st['river']} feet deep.")
        return
    if how == "ferry":
        if st["cash"] < FERRY:
            raise ValueError(
                f"ferry: it costs {money(FERRY)} and you have {money(st['cash'])}"
            )
        st["cash"] -= FERRY
        told.append(f"You pay {money(FERRY)} and the ferry takes you across.")
    elif rng.below(100) < max(0, depth - 2) * 12:
        lost = st["food"] // 2
        st["food"] -= lost
        told.append(
            f"The wagon is swamped fording the river; {lost} lb of food is lost."
        )
        if rng.below(100) < 40:
            die(st, rng.pick(alive(st)), told, "is swept away and drowns")
    else:
        told.append("You ford the river safely.")
    st["river"] = None
    st["next"] += 1
    day(st, rng, told, "steady", "filling", False)


def buy(st: dict, told: list[str], spec: str) -> None:
    if not at_store(st):
        raise ValueError("buy: there's a store at Independence and at each fort only")
    cost, got = 0, {}
    for part in spec.split("+"):
        name, _, n = part.partition("=")
        if name not in PRICES or not n.isdigit() or int(n) < 1 or name in got:
            raise ValueError(
                f"buy/{spec}: {part!r} isn't thing=number, one of {', '.join(PRICES)}"
            )
        got[name] = int(n)
        cost += int(n) * (PRICES[name] if st["miles"] == 0 else PRICES[name] * 5 // 4)
    if cost > st["cash"]:
        raise ValueError(
            f"buy/{spec}: that costs {money(cost)} and you have {money(st['cash'])}"
        )
    st["cash"] -= cost
    for name, n in got.items():
        st[name] += n
    told.append(
        f"You buy {', '.join(f'{n} {k}' for k, n in got.items())} for {money(cost)}."
    )


def hunt(st: dict, rng: Stream, told: list[str]) -> None:
    if st["ammo"] < 1:
        raise ValueError("hunt: there's no ammunition")
    rounds = min(st["ammo"], 10)
    st["ammo"] -= rounds
    day(st, rng, told, "steady", "filling", False)
    if rng.below(100) < 30:
        told.append(f"You fire {rounds} rounds and bring nothing back.")
    else:
        meat = rounds * 10 + rng.below(50)
        st["food"] += meat
        told.append(f"You fire {rounds} rounds and bring back {meat} lb of meat.")


def choose(word: str, table: dict, move: str) -> str:
    if word not in table:
        raise ValueError(f"{move}: {word!r} isn't one of {', '.join(table)}")
    return word


def act(st: dict, rng: Stream, move: str) -> list[str]:
    told: list[str] = []
    cmd, *args = move.split("/")
    if st["river"] is not None and move not in ("ford", "ferry", "wait"):
        raise ValueError(f"{move}: a river lies ahead; ford, ferry or wait")
    if cmd == "go" and len(args) in (0, 2):
        pace = choose(args[0], PACES, move) if args else "steady"
        ration = choose(args[1], RATIONS, move) if args else "filling"
        travel(st, rng, told, pace, ration)
    elif cmd == "rest" and len(args) in (0, 1):
        ration = choose(args[0], RATIONS, move) if args else "filling"
        for _ in range(3):
            if st["status"] == "open":
                day(st, rng, told, "steady", ration, False)
    elif cmd == "hunt" and not args:
        hunt(st, rng, told)
    elif cmd in ("ford", "ferry", "wait") and not args:
        if st["river"] is None:
            raise ValueError(f"{move}: there's no river here")
        cross(st, rng, told, cmd)
    elif cmd == "buy" and len(args) == 1:
        buy(st, told, args[0])
    else:
        raise ValueError(
            f"{move!r} isn't a move: go, go/PACE/RATIONS, rest, hunt, buy/oxen=4+food=800, "
            "ford, ferry or wait"
        )
    stuck = st["oxen"] == 0 and not (at_store(st) and st["cash"] >= PRICES["oxen"])
    if st["status"] == "open" and stuck:
        end(st, "lost", told, "With no oxen you can go no further.")
    if st["status"] == "open":
        told.extend(report(st))
    return told


def game(seed: bytes, moves: list[str]) -> dict:
    """Play `moves` on the road `seed` gives: what each told, and how it ended."""
    if len(moves) > MAX_MOVES:
        raise ValueError(f"at most {MAX_MOVES} moves a game")
    st, rng = start(seed)
    opening = [f"You leave Independence with {money(st['cash'])}. {PARTY} in the party: "
               f"{', '.join(p['name'] for p in st['people'])} (the leader first).",
               "The store sells " + ", ".join(f"{k} at {money(v)}" for k, v in PRICES.items()) + "."]  # fmt: skip
    told = []
    for m in moves:
        if st["status"] != "open":
            raise ValueError(f"{m}: the game is already over; no more moves")
        told.append(act(st, rng, m))
    return {"generator": GENERATOR, "opening": opening, "moves": list(moves),
            "told": told, "status": st["status"], "day": st["day"],
            "miles": st["miles"], "alive": [p["name"] for p in alive(st)],
            "food": st["food"], "ammo": st["ammo"], "oxen": st["oxen"],
            "cash": st["cash"]}  # fmt: skip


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
        for key in ("opening", "told", "status", "day", "miles", "alive", "food",
                    "ammo", "oxen", "cash"):  # fmt: skip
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
        who="trail",
        seed=text,
        by=by,
        **g,
    )
    print(transcript(g))
    print(f"\n{g['status']}: mile {g['miles']} of {GOAL}, {len(g['alive'])} of {PARTY} "
          f"alive   (row {row['n']})")  # fmt: skip
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
