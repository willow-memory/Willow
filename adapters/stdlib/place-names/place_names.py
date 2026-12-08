"""place_names.py: every place your files name, and every line each is
mentioned, known by what the files do with a name, not a gazetteer.

    python adapters/stdlib/place-names/place_names.py --box DIR [WHERE] [--at FILE] [--regions FILE [--to FOLDER]] [--json]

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

With `--at FILE`, a GeoJSON file of points or a JSON array of records with
a lat and a lng, a record whose value names a place whole gives it a point,
and the list says where each is: the center of its points where they lie
within 25 km of it, as a town's do; a region where they lie wider, or where
its records hold every one of another place's and more ("Illinois, holding
Chicago's"). No field is taken to be the city.

With `--regions FILE`, the person's own list of regions, a region a line
and each place inside it indented under it, its other names after ` = `:

    United States = US = USA
      West
        California = CA
          Inland Empire
            Temecula
            Oak Glen

each place on it the files write as a name (capitalized, as a place's shape
asks) is a place, and the list says the regions it is in ("Temecula ...;
in Inland Empire, California, West, United States"); a region holds every
line of the places under it, so WHERE "inland empire" gives Temecula's and
Oak Glen's. A name twice on the list is refused: it would be two places.

With `--to FOLDER` as well, apart from what the box reads, each place on the
list gets a file, a passage for each file that mentions it: "Temecula, in
Inland Empire, California, West, United States: Temecula Scooter Rally -
2004", the title of the record that mentions it (or the line), and where.
A box that reads the folder answers "rallies in the Inland Empire".

It only reads, but for `--to`. Exit codes, the kernel's: 0 places found, or
written; 42 none, or WHERE is no place the files name, or no place on the
list to write; 2 refused, or an --at file with no point.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "people"))
import kernel  # noqa: E402
import people  # noqa: E402

USAGE = (
    "usage: place_names.py --box DIR [WHERE] [--at FILE] "
    "[--regions FILE [--to FOLDER]] [--json]"
)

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


#: a town's points lie this close to their center; a place's wider apart is
#: a region, with no one point
TOWN_KM = 25
LAT = ("lat", "latitude")
LNG = ("lng", "lon", "long", "longitude")


def records(path: Path) -> list[tuple[tuple[float, float], list[str]]]:
    """Each record of a coordinates file as (its point, its words): a
    GeoJSON point feature and its properties, or an object of an array with
    a lat and a lng (or lon, latitude, longitude) and its string values.
    ValueError when the file holds no point."""
    return records_of(json.loads(path.read_text(encoding="utf-8")))


def records_of(data) -> list[tuple[tuple[float, float], list[str]]]:
    """records(), of JSON already read."""
    out = []
    if isinstance(data, dict) and data.get("type") == "FeatureCollection":
        for f in data.get("features") or []:
            geo = (f or {}).get("geometry") or {}
            xy = geo.get("coordinates")
            if geo.get("type") == "Point" and isinstance(xy, list) and len(xy) >= 2:
                props = f.get("properties") or {}
                out.append(
                    ((xy[1], xy[0]), [v for v in props.values() if isinstance(v, str)])
                )
    elif isinstance(data, list):
        for r in data:
            if not isinstance(r, dict):
                continue
            lat = next((r[k] for k in LAT if k in r), None)
            lng = next((r[k] for k in LNG if k in r), None)
            if all(
                isinstance(v, (int, float)) and not isinstance(v, bool)
                for v in (lat, lng)
            ):
                out.append(((lat, lng), [v for v in r.values() if isinstance(v, str)]))
    out = [(xy, words) for xy, words in out if all(map(math.isfinite, xy))]
    if not out:
        raise ValueError(
            "no point in it: a GeoJSON point, or an array of objects with lat and lng"
        )
    return out


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """The distance between two points on the earth, by the haversine."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = (
        math.sin((la2 - la1) / 2) ** 2
        + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(min(1.0, h)))


def located(names: set[str], recs: list) -> dict[str, str]:
    """{place: where it is}, for each place a record's value names whole:
    the center of its points where they lie within TOWN_KM of it, and a
    region where they lie wider (across: the farthest two apart), or where its records hold all of another
    place's and more (Illinois holds Chicago's)."""
    held: dict[str, set[int]] = {}
    for i, (_, words) in enumerate(recs):
        for w in words:
            k = key(w)
            if k in names:
                held.setdefault(k, set()).add(i)
    out = {}
    for w, ids in held.items():
        pts = [recs[i][0] for i in ids]
        mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        wide = max(km(mid, p) for p in pts)
        holds = next((o for o, other in held.items() if other < ids), None)
        n = f"{len(pts)} point{'s' if len(pts) != 1 else ''}"
        if wide > TOWN_KM:
            out[w] = (
                f"a region: {n} across {round(max(km(p, q) for p in pts for q in pts))} km"
            )
        elif holds:
            out[w] = f"a region: {n}, holding {people.shown(holds)}'s"
        else:
            out[w] = f"at {mid[0]:.4f}, {mid[1]:.4f} ({n})"
    return out


def roster(
    found: dict[str, list[dict]],
    at: dict[str, str] | None = None,
    inside: dict[str, str] | None = None,
    named: dict[str, str] | None = None,
) -> list[str]:
    """A row a place, most mentioned first; a place on a regions list by
    the name the list writes ("Mid-Atlantic"), and where it is."""
    named = named or {}
    rows = sorted(found.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    width = max(len(named.get(w) or people.shown(w)) for w, _ in rows)
    out = []
    for w, ms in rows:
        files = len({m["path"] for m in ms})
        dated = sorted(m["when"] for m in ms if m["when"])
        span = f", {people.day(dated[0])} to {people.day(dated[-1])}" if dated else ""
        line = f"{len(ms):>5}  {named.get(w) or people.shown(w):<{width}}  in {files} file{'s' if files != 1 else ''}{span}"
        line = f"{line}; {at[w]}" if at and w in at else line
        out.append(f"{line}; in {inside[w]}" if inside and inside.get(w) else line)
    out.append(
        f"{len(rows)} place{'s' if len(rows) != 1 else ''}, by what the files do with a name"
    )
    return out


def report(
    found: dict[str, list[dict]],
    at: dict[str, str] | None = None,
    file: str = "",
    named: dict[str, str] | None = None,
) -> dict:
    """The list and every place's lines as one report: a group a place,
    most mentioned first, a row a mention, oldest first, undated last; with
    a coordinates file, its say on the place first."""
    doc = people.report(found)
    for g in doc["groups"]:
        w = key(g["name"])
        g["name"] = (named or {}).get(w) or g["name"]
        if at and w in at:
            g["rows"].insert(0, {"where": file, "what": at[w]})
    n = len(doc["groups"])
    doc["addon"] = "place-names"
    doc["said"] = f"{n} place{'s' if n != 1 else ''}, by what the files do with a name"
    return doc


# ── the person's regions ────────────────────────────────────────────────────
#: what a file name may not hold, on any system the folder is copied to
UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')


def regions(
    text: str,
) -> tuple[dict[str, list[list[str]]], dict[str, str], dict[str, str]]:
    """A regions list read: {place: where it is, each a chain of regions,
    nearest first}, {any of its names: the place}, {place: its name as the
    list writes it}. A region a line, a place inside it indented under it,
    its other names after ' = ', '#' a note. A name may stand under two
    regions, as Syracuse is in New York and in Utah; ValueError on a name
    given twice in the same region, or one of its names another place's."""
    up: dict[str, list[list[str]]] = {}
    alias: dict[str, str] = {}
    shown: dict[str, str] = {}
    stack: list[tuple[int, str]] = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        names = [x.strip() for x in line.split("=") if x.strip()]
        if not names:
            continue
        indent = len(line) - len(line.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        place = key(names[0])
        inside = [k for _, k in reversed(stack)]
        if inside in up.get(place, []):
            raise ValueError(f"line {n}: {names[0]} is on the list already")
        for x in names:
            if alias.get(key(x), place) != place:
                raise ValueError(f"line {n}: {x} is another place's name")
            alias[key(x)] = place
        up.setdefault(place, []).append(inside)
        shown.setdefault(place, names[0])
        stack.append((indent, place))
    return up, alias, shown


def capitals(text: str) -> dict[str, re.Pattern]:
    """The list's short names in capitals ("US", "CA", "UK"), each matched
    only as written: "us", "or" and "Co." are words, not places."""
    out = {}
    for raw in text.splitlines():
        for x in raw.split("#", 1)[0].split("="):
            x = x.strip()
            if x.isupper() and len(x.replace(".", "")) <= 4:
                out[key(x)] = re.compile(rf"(?<![\w.]){re.escape(x)}(?![\w])")
    return out


#: a field that says which region a record is in: `state_province: Utah`
SAYS_REGION = re.compile(
    r"^\s*[\w ]*?(?:county|state|province|region|country)[\w ]*:\s*(\S.*?)\s*$",
    re.IGNORECASE,
)


def records_say(pile, alias, caps) -> dict[str, list[tuple[int, int, set[str]]]]:
    """Each passage's own word on where it is: the places on the list its
    region fields name, as (first line, last line, places)."""
    out: dict[str, list[tuple[int, int, set[str]]]] = {}
    for c in pile:
        lines = c["text"].splitlines()
        said = set()
        for ln in lines:
            m = SAYS_REGION.match(ln)
            w = key(m.group(1)) if m else ""
            if w in alias and (w not in caps or caps[w].search(m.group(1))):
                said.add(alias[w])
        out.setdefault(c["path"], []).append(
            (c["line"], c["line"] + len(lines) - 1, said)
        )
    return out


def placed(w: str, m: dict, up, says) -> tuple[list[str] | None, set[str], bool]:
    """Where a mention of a place on the list is: the one of its chains its
    passage's region fields fit, and the places they name that fit none.
    None where none fits, or no field tells two apart; a field naming a
    place inside it (Ohio, for the United States) fits. And whether the
    record said anything of where it is."""
    chains = up.get(w, [])
    said = next(
        (s for a, b, s in says.get(m["path"], []) if a <= m["line"] <= b), set()
    )
    said = {r for r in said if r != w and not any(w in c for c in up.get(r, []))}
    fits = [c for c in chains if said <= set(c)]
    if len(fits) == 1 and (said or len(chains) == 1):
        return fits[0], set(), bool(said)
    return None, set() if fits else said, bool(said)


def inside_none(w: str, text: str, longer: list[str]) -> bool:
    """Whether a line names w apart from any longer name on the list that
    holds it: "Virginia" in "West Virginia" is no mention of Virginia."""
    t = text.casefold()
    for x in sorted(longer, key=len, reverse=True):
        t = re.sub(rf"(?<!\w){re.escape(x)}(?!\w)", " ", t)
    return re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t) is not None


def within(found: dict[str, list[dict]], up, says) -> dict[str, list[dict]]:
    """Each region's lines: its own, and every place's under it, once each;
    a mention whose region its record doesn't settle stays its place's."""
    out: dict[str, dict] = {}
    for w, ms in found.items():
        for m in ms:
            c = placed(w, m, up, says)[0] or []
            for r in [w, *c]:
                out.setdefault(r, {}).setdefault((m["path"], m["line"]), m)
    return {
        r: sorted(ms.values(), key=lambda m: (m["path"], m["line"]))
        for r, ms in out.items()
        if ms
    }


def chain(w: str, up, shown: dict[str, str], c: list[str] | None = None) -> str:
    """Where a place is, by the list: its regions nearest first, or, where
    the list has it in two, the nearest of each ("New York or Utah")."""
    chains = [c] if c is not None else up.get(w, [])
    if len(chains) == 1:
        return ", ".join(shown[r] for r in chains[0])
    return " or ".join(shown[c[0]] if c else "nowhere" for c in chains)


#: a passage --to writes: never read back as a mention of its place
OWN = re.compile(r"^.+?(?:, in .+?)?: .+  \(\S.*:\d+\)$")


def passages(pile: list[dict]) -> dict[str, list[tuple[int, int, str]]]:
    """Each file's passages as (first line, last line, its title), the
    title a `title:` line's value, '' where it has none."""
    out: dict[str, list[tuple[int, int, str]]] = {}
    for c in pile:
        lines = c["text"].splitlines()
        title = next((ln.split(":", 1)[1].strip() for ln in lines
                      if ln.strip().lower().startswith("title:")), "")  # fmt: skip
        out.setdefault(c["path"], []).append(
            (c["line"], c["line"] + len(lines) - 1, title)
        )
    return out


def written(folder: Path, own: dict[str, list[dict]], up, shown, pile, says) -> int:
    """A file for each place on the list the files mention, a passage for
    each passage that does: where it is, the title of the record (or its
    line of most words), and the line that says so when that is another; a
    name said in several files, once. Where it is, as the record's own
    region fields settle it; where they don't, each region the list has it
    in, and where they name another, both, the list's and the record's."""
    spans = passages(pile)
    n = 0
    for w, ms in sorted(own.items()):
        if w not in up:
            continue
        by_passage: dict[tuple, list[dict]] = {}
        for m in ms:
            if OWN.match(m["text"]):
                continue
            span = next((s for s in spans.get(m["path"], [])
                         if s[0] <= m["line"] <= s[1]), (m["line"], m["line"], ""))  # fmt: skip
            by_passage.setdefault((m["path"], span), []).append(m)
        blocks: dict[str, tuple[int, str]] = {}
        for (path, span), got in by_passage.items():
            c, other, spoke = placed(w, got[0], up, says)
            where = chain(w, up, shown, c)
            if other:  # "Gambier, in Ohio by the list, Ontario by the record"
                theirs = sorted(other, key=lambda r: (-max(map(len, up[r])), r))
                where = (f"{where} by the list, "
                         f"{', '.join(shown[r] for r in theirs)} by the record")  # fmt: skip
            prose = [
                m for m in got if "/" not in m["text"]
            ] or got  # not a path or link
            m = max(prose, key=lambda m: (len(kernel.words(m["text"])), -m["line"]))
            name = span[2] or m["text"]
            said = f", by “{m['text']}”" if span[2] and span[2] not in m["text"] else ""
            settled = 0 if spoke else 1 if c is not None else 2
            if blocks.get(name.casefold(), (3,))[0] <= settled:
                continue  # said already, as surely: a record's own word first
            blocks[name.casefold()] = (
                settled,
                (
                    f"{shown[w]}{', in ' + where if where else ''}: {name}{said}"
                    f"  ({path}:{m['line']})"
                ),
            )
        if not blocks:
            continue
        (folder / UNSAFE.sub("-", f"{shown[w]}.txt")).write_text(
            "\n\n".join(b for _, b in blocks.values()) + "\n", encoding="utf-8"
        )
        n += 1
    return n


def read_by(cfg: dict, folder: Path) -> bool:
    """Whether the box reads the folder: its pile or a source holds it, or
    it holds them. A box's files are never written to."""
    here = folder.resolve()
    reads = [Path(cfg["pile"])] if "pile" in cfg else []
    reads += list(kernel.sources(cfg).values())
    return any(
        here == r or r in here.parents or here in r.parents
        for r in (x.resolve() for x in reads)
    )


def nowhere(said: str) -> dict:
    return {"addon": "place-names", "state": "empty", "said": said, "groups": []}


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    opts, args, it = {}, [], iter(a for a in argv if a != "--json")
    for a in it:
        if a in ("--box", "--at", "--regions", "--to"):
            if a in opts:
                args.append(a)
            opts[a] = next(it, "")
        else:
            args.append(a)
    if (
        not opts.get("--box")
        or "" in (opts.get("--at"), opts.get("--regions"), opts.get("--to"))
        or ("--to" in opts and "--regions" not in opts)
        or len(args) > 1
        or any(a.startswith("-") for a in args)
    ):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    recs = []
    if "--at" in opts:
        try:
            recs = records(Path(opts["--at"]))
        except (OSError, UnicodeDecodeError, ValueError) as e:
            print(f"refused: --at {opts['--at']}: {e}", file=sys.stderr)
            return kernel.REFUSED
    up: dict[str, list[list[str]]] = {}
    alias: dict[str, str] = {}
    shown: dict[str, str] = {}
    caps: dict[str, re.Pattern] = {}
    if "--regions" in opts:
        try:
            text = Path(opts["--regions"]).read_text(encoding="utf-8")
            up, alias, shown = regions(text)
            caps = capitals(text)
        except (OSError, UnicodeDecodeError, ValueError) as e:
            print(f"refused: --regions {opts['--regions']}: {e}", file=sys.stderr)
            return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    cfg = kernel.config(box)
    folder = Path(opts.get("--to", "."))
    if "--to" in opts and (not folder.is_dir() or read_by(cfg, folder)):
        print(f"refused: --to {opts['--to']}: a folder that is there, apart from "
              "what the box reads", file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    pile = kernel.pile_of_box(cfg)
    names = places(pile) | {
        w for w in alias if w in caps or people.written_as_name(pile, w)
    }
    if not names:
        said = "No name in your folder is written the way a place is."
        print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    found = people.mentions(pile, names)
    for w, shape in caps.items():
        if w in found:
            found[w] = [m for m in found[w] if shape.search(m["text"])]
    for w in [w for w in found if w in alias]:  # "West Virginia" isn't Virginia
        longer = [x for x in alias if x != w and re.search(rf"\b{re.escape(w)}\b", x)]
        found[w] = [m for m in found[w] if inside_none(w, m["text"], longer)]
    for w in [w for w in found if alias.get(w, w) != w]:  # "CA" is California
        found.setdefault(alias[w], []).extend(found.pop(w))
    found = {w: ms for w, ms in found.items() if ms or w not in alias}
    says = records_say(pile, alias, caps) if up else {}
    if "--to" in opts:
        n = written(folder, found, up, shown, pile, says)
        print(f"wrote {n} place{'s' if n != 1 else ''} on the list to {opts['--to']}")
        return kernel.ALIVE if n else kernel.ESCALATE
    if up:
        found = {**found, **within(found, up, says)}
    at = located(names, recs)
    file = Path(opts.get("--at", "")).name
    if args:
        where = " ".join(args[0].lower().split())
        if where not in found:
            said = f'No place your files name answers to "{args[0]}".'
            print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
            return kernel.ESCALATE
        found = {where: found[where]}
        if not as_json:
            if where in at:
                print(f"{file}: {at[where]}")
            lines = people.drill(where, found[where])
            if where in shown:  # the list's own name, not a guess at its case
                lines[-1] = lines[-1].replace(
                    f'"{people.shown(where)}"', f'"{shown[where]}"'
                )
            for line in lines:
                print(line)
            return kernel.ALIVE
    if as_json:
        print(json.dumps(report(found, at, file, shown), ensure_ascii=False))
        return kernel.ALIVE
    inside = {w: chain(w, up, shown) for w in found if w in up}
    for w in inside:  # the record's word against the list's, counted
        n = sum(1 for m in found[w] if placed(w, m, up, says)[1])
        if n:
            inside[w] += f"; {n} line{'s' if n != 1 else ''} the record puts elsewhere"
    for line in roster(found, at, inside, shown):
        print(line)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
