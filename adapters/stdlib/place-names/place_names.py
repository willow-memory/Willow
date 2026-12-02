"""place_names.py: every place your files name, and every line each is
mentioned, known by what the files do with a name, not a gazetteer.

    python adapters/stdlib/place-names/place_names.py --box DIR [WHERE] [--json]

The places your folder speaks of, most mentioned first, and, named, any one
of them with every line it's mentioned on:

    $ python adapters/stdlib/place-names/place_names.py --box DIR
       41  Moab            in 9 files, 2003-04-12 to 2014-05-03
        6  Jemez Mountains  in 3 files, 2003-08-01 to 2026-02-19
    2 places, by what the files do with a name

**A place is known by what the files do with a name**, not by a list of
places: at least once the files write it in a place's shape,

- as the value of a field that says it holds a place (`city: Las Vegas`,
  `state_province: Utah`, `venue: Paliza`: city, town, village, county,
  state, province, region, country, location, venue, place, hometown);
- before a comma and a region's two capitals ("Jemez Mountains, NM");
- after in, at, near or outside, with a comma and another name after it
  ("Hosted by Ogden, Utah", "rode out near Moab, Utah");
- after held, hosted, based, located, born, raised, lived, lives or moved,
  and in, at, near or to ("hosted in Paliza", "moved to Tucson");

and, as the people add-on asks of a person's name, it is written
capitalized at least as often as lowercase, and isn't a month's or a
weekday's name. A name of several words is kept whole ("San Luis Obispo",
"Hill Street Coffee House").

A mention is a line that writes the name, in any case, dated as the people
add-on dates one: by the line, the nearest date above it in its file, or the
file's name; WHERE is matched whole, case aside. `--json` gives the list and
every place's lines as one report (adapters/stdlib/ci/README.md, the report
contract).

It only reads. Exit codes, the kernel's: 0 places found; 42 none, or WHERE
is no place the files name; 2 refused.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "people"))
import kernel  # noqa: E402
import people  # noqa: E402

USAGE = "usage: place_names.py --box DIR [WHERE] [--json]"

#: a place's name: people's shape, and a short word's stop before a word of
#: the name ("St. Louis", "Mt. Hood"), never last ("moved to Wed. REBOOK")
FULL = r"[A-ZÀ-Ö][a-zà-öø-ÿ'’]+"
STOP = r"[A-ZÀ-Ö][a-z]{1,2}\.\s+"
NAME = (
    rf"(?:{STOP})*{FULL}(?:\s+(?:(?:{'|'.join(people.SMALL)})\s+)?(?:{STOP})*{FULL})*"
)
#: a month's or a weekday's short form, which no more names a place than its
#: full name does ("Wed", "Sept")
SHORT = frozenset(w[:3] for w in people.NEVER) | {"sept", "tues", "thur", "thurs"}
#: a field that says it holds a place: "city: Las Vegas", "state_province: Utah"
FIELDS = (
    "city|town|village|county|state|province|region|country|location|venue"
    "|place|hometown"
)
FIELD = re.compile(
    rf"^\s*(?:[\w-]*[_-])?(?i:{FIELDS})(?:[_-][\w-]*)?\s*:\s*(?P<a>{NAME})\s*$"
)
#: a town before its region's two capitals: "Jemez Mountains, NM"
REGION = re.compile(rf"(?P<b>{NAME}),\s+[A-Z]{{2}}(?![\w'’-])")
#: in a place, with a place after the comma: "in Ogden, Utah", where Utah
#: is a place by another shape ("Up in Smoke, Down in Flames" is a title)
IN_PAIR = re.compile(
    rf"\b(?i:in|at|near|outside|hosted\s+by)\s+(?:the\s+)?(?P<c>{NAME}),\s+(?P<e>{NAME})"
)
#: what only a place follows: "hosted in Paliza", "moved to Tucson"; lives
#: and lived only in lowercase ("9 Lives at the End of Days" is a title)
SETTLED = re.compile(
    r"\b(?:(?i:held|hosted|based|located|born|raised|moved)|lived|lives)"
    rf"\s+(?i:in|at|near|to)\s+(?:the\s+)?(?P<d>{NAME})"
)
SHAPES = (FIELD, REGION, SETTLED)


def key(name: str) -> str:
    return " ".join(name.lower().split())


def named(line: str) -> list[str]:
    """The names the line writes in a place's own shape, lowercased, an
    abbreviation's stop kept ("st. louis"), a name of several words whole."""
    return [
        key(next(filter(None, got.groups())))
        for shape in SHAPES
        for got in shape.finditer(line)
    ]


def paired(line: str) -> list[tuple[str, str]]:
    """Each (name, the name after its comma) the line writes after in, at,
    near or outside: a place where the second is one."""
    return [(key(got["c"]), key(got["e"])) for got in IN_PAIR.finditer(line)]


def places(pile: list[dict]) -> set[str]:
    """The names the files treat as places: written once in a place's shape,
    in a file that isn't code, capitalized at least as often as lowercase,
    and no month or weekday, in full or short, and no small word."""
    seen: set[str] = set()
    pairs: list[tuple[str, str]] = []
    for c in pile:
        if Path(c["path"]).suffix.lower() in people.CODE:
            continue
        for line in c["text"].splitlines():
            seen.update(named(line))
            pairs += paired(line)
    seen |= {a for a, b in pairs if b in seen}
    return {
        w
        for w in seen
        if w not in people.NEVER
        and w not in SHORT
        and w not in kernel.FUNCTION
        and people.written_as_name(pile, w)
    }


def roster(found: dict[str, list[dict]]) -> list[str]:
    rows = sorted(found.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    width = max(len(people.shown(w)) for w, _ in rows)
    out = []
    for w, ms in rows:
        files = len({m["path"] for m in ms})
        dated = sorted(m["when"] for m in ms if m["when"])
        span = f", {people.day(dated[0])} to {people.day(dated[-1])}" if dated else ""
        out.append(
            f"{len(ms):>5}  {people.shown(w):<{width}}  in {files}"
            f" file{'s' if files != 1 else ''}{span}"
        )
    out.append(
        f"{len(rows)} place{'s' if len(rows) != 1 else ''}, by what the files do with a name"
    )
    return out


def report(found: dict[str, list[dict]]) -> dict:
    """The list and every place's lines as one report: a group a place,
    most mentioned first, a row a mention, oldest first, undated last."""
    doc = people.report(found)
    n = len(doc["groups"])
    doc["addon"] = "place-names"
    doc["said"] = f"{n} place{'s' if n != 1 else ''}, by what the files do with a name"
    return doc


def nowhere(said: str) -> dict:
    return {"addon": "place-names", "state": "empty", "said": said, "groups": []}


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    opts, args, it = {}, [], iter(a for a in argv if a != "--json")
    for a in it:
        if a == "--box":
            opts[a] = next(it, "")
        else:
            args.append(a)
    if not opts.get("--box") or len(args) > 1 or any(a.startswith("-") for a in args):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    pile = kernel.pile_of_box(kernel.config(box))
    names = places(pile)
    if not names:
        said = "No name in your folder is written the way a place is."
        print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    found = people.mentions(pile, names)
    if args:
        where = " ".join(args[0].lower().split())
        if where not in found:
            said = f'No place your files name answers to "{args[0]}".'
            print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
            return kernel.ESCALATE
        found = {where: found[where]}
        if not as_json:
            for line in people.drill(where, found[where]):
                print(line)
            return kernel.ALIVE
    if as_json:
        print(json.dumps(report(found), ensure_ascii=False))
        return kernel.ALIVE
    for line in roster(found):
        print(line)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
