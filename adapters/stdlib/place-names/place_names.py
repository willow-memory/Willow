"""place_names.py: every place your files name, and every line each is
mentioned, known by what the files do with a name, not a gazetteer.

    python adapters/stdlib/place-names/place_names.py --box DIR [WHERE] [--at FILE] [--regions FILE [--to FOLDER]] [--draft] [--json]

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

With `--draft`, a regions list drafted from the chains the files write
("Milford, Seward, Nebraska, USA"), biggest first, and the places seen in
no chain; with --regions too, only what the list lacks. It only prints.
"""

from __future__ import annotations

import difflib
import itertools
import json
import math
import re
import sys
import types
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "people"))
import kernel  # noqa: E402
import people  # noqa: E402

USAGE = (
    "usage: place_names.py --box DIR [WHERE] [--at FILE] "
    "[--regions FILE [--to FOLDER]] [--draft] [--things] [--lang LL[,LL]] [--json]"
)

#: what a tree writes where it doesn't know the place: no place's name
NOWHERE = frozenset(("unknown", "unk", "unkn", "not known", "none", "n/a", "na"))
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
#: a date as a family tree writes one between an event and its place: "12
#: MAR 1871", "ABT 1865", "bet. 1840 and 1842"
DATEISH = (
    r"(?:\s+(?:(?i:abt|bef|aft|est|cal|bet|and|about|circa|ca|c|jan|feb|mar|apr"
    r"|may|jun|jul|aug|sep|sept|oct|nov|dec|january|february|march|april|june"
    r"|july|august|september|october|november|december)\.?|\d{1,4}(?:st|nd|rd|th)?,?))+"
)
#: a life's event and where it was, a date between or not: "born 12 MAR 1871
#: in Milford", "buried in Saint John's Cemetery"
EVENT = re.compile(
    r"\b(?i:born|died|buried|married|christened|baptized|baptised|confirmed"
    rf"|emigrated|immigrated|naturalized)(?:{DATEISH})?\s+(?i:in|at|near)\s+"
    rf"(?:the\s+)?(?P<f>{NAME})"
)
#: where a family tree file says a life's event was: "2 PLAC Gambier, Knox,
#: Ohio, USA", as GEDCOM writes it
GEDCOM = re.compile(rf"^\s*\d+\s+PLAC\s+(?P<g>{NAME})")
SHAPES = (FIELD, REGION, SETTLED, EVENT, GEDCOM)
#: a place's region after its comma, as a tree writes a place whole:
#: "Milford, Seward, Nebraska"
CHAINED = re.compile(rf"\s*,\s*(?P<x>{NAME})(?=\s*(?:[,;.]|$))")


def key(name: str) -> str:
    return " ".join(name.lower().split())


def named(line: str) -> list[str]:
    """The names the line writes in a place's own shape, lowercased, an
    abbreviation's stop kept ("st. louis"), a name of several words whole."""
    out = []
    for shape in SHAPES:
        for got in shape.finditer(line):
            out.append(key(next(filter(None, got.groups()))))
            if shape in (SETTLED, EVENT, GEDCOM):  # and the chain the line writes after
                at, more_ = got.end(), []
                while more := CHAINED.match(line, at):
                    more_.append(key(more["x"]))
                    at = more.end()
                if not re.match(r"\s*,?\s*(?i:and|or|&)\b", line[at:]):
                    out += more_  # "Manila, La Union, and Vigan" is a list
    return out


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
        and w not in NOWHERE
        and w not in SHORT
        and w not in kernel.FUNCTION
        and as_name(pile, w)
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
        place = fold(key(names[0]))
        inside = [k for _, k in reversed(stack)]
        if inside in up.get(place, []):
            raise ValueError(f"line {n}: {names[0]} is on the list already")
        for x in names:
            if alias.get(fold(key(x)), place) != place:
                raise ValueError(f"line {n}: {x} is another place's name")
            short = x.rstrip(".")  # "Ind." is written "Ind" too
            bare = (
                [short] if x != short and len(short) >= 3 and "." not in short else []
            )
            for f in [g for y in (x, *bare) for g in forms(fold(key(y)))]:
                alias.setdefault(f, place)  # "Saint Louis" is "St. Louis"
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
                out[fold(key(x))] = re.compile(rf"(?<![\w.]){re.escape(x)}(?![\w])")
    return out


#: a field that says which region a record is in: `state_province: Utah`
SAYS_REGION = re.compile(
    r"^\s*[\w ]*?(?:county|state|province|region|country)[\w ]*:\s*(\S.*?)\s*$",
    re.IGNORECASE,
)
#: a field that says which place a record is of: `city: Gambier`
SAYS_OWN = re.compile(
    r"^\s*[\w ]*?(?:city|town|village|location|venue|place|hometown)[\w ]*:"
    r"\s*(\S.*?)\s*$",
    re.IGNORECASE,
)
#: a word a place's name is written short in, and its other forms: one name
#: ("St Louis", "St. Louis", "Saint Louis"); never a name of one word alone
FORMS = (
    ("saint", "st", "st."),
    ("fort", "ft", "ft."),
    ("mount", "mt", "mt."),
    ("county", "co", "co."),
    ("township", "twp", "twp."),
    ("point", "pt", "pt."),
)
#: what a part of a tree's place may end in that says what kind of region,
#: not which: "Seward" and "Seward Co." are one county
KINDS = frozenset(("county", "co", "co.", "twp", "twp.", "township", "parish"))
#: a place the file isn't sure of: "prob. Milford", "[Milford]", "Milford?"
HEDGE_BEFORE = re.compile(
    r"(?:\b(?i:prob(?:ably)?|poss(?:ibly)?|perh(?:aps)?|maybe|nr|near|abt|about"
    r"|circa|ca)\.?\s+|\[\s*)$"
)
HEDGE_AFTER = re.compile(r"^\s*[?\]]")
#: where a line's clause ends: a semicolon, a bracket, a sentence's stop
#: (not a short word's: "St. Louis", "Co.")
CLAUSE = re.compile(
    r"[;()\n]|(?<=[a-z]{3})(?<!prob)(?<!poss)(?<!perh)(?<!abt)\.\s+(?=[A-Z])"
)
ZIP = re.compile(r"\s*\b\d{5}(?:-\d{4})?$")


def fold(text: str) -> str:
    """Accents aside: "Tábor" is "Tabor", "Côte" is "Cote"; and a hyphen
    between letters a space, so "Trois-Rivières" is one name of two words."""
    return HYPHEN.sub(" ", "".join(
        ch
        for ch in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(ch)
    ))  # fmt: skip


#: a hyphen inside a name: "Saint-Étienne", "Austria-Hungary"
HYPHEN = re.compile(r"(?<=\w)-(?=\w)")
#: the languages' own small words, inside a name: "Frankfurt am Main"
SMALLS: set[str] = set()


def as_name(pile: list[dict], name: str) -> bool:
    """A name is written as one at least as often as all in lowercase:
    each word capitalized, or a small word (people's, or a language's this
    was given: "am", "de", "van"), or in a script with no capitals
    ("القاهرة"), which is always written as itself."""
    small = set(people.SMALL) | SMALLS
    up = low = 0
    for c in pile:
        for got in people.as_word(name).finditer(c["text"]):
            words = got.group().split()
            up += all(
                w[0].isupper() or w.lower() in small or w.lower() == w.upper()
                for w in words
            )
            low += got.group().islower()
    return up > 0 and up >= low


def languages(langs: str) -> set[str]:
    """The small words of each language named ("de,fr"), from its words
    add-on beside this one; ValueError for one that isn't here."""
    out: set[str] = set()
    for lang in filter(None, (x.strip() for x in langs.split(","))):
        path = HERE.parent / f"words-{lang}" / f"words_{lang}.py"
        if not lang.isalpha() or not path.is_file():
            raise ValueError(f"no words add-on for {lang!r} here (words-{lang})")
        mod = types.ModuleType(f"place_names_words_{lang}")
        mod.__file__ = str(path)
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), mod.__dict__)
        out |= {fold(w) for w in mod.COMMON} | set(mod.COMMON)
    return out


def forms(name: str) -> set[str]:
    """A name's forms, a short word written each way it is: "st. louis",
    "st louis", "saint louis"; a name of one word is only itself."""
    words = name.split()
    if len(words) < 2:
        return {name}
    each = [next((f for f in FORMS if w in f), (w,)) for w in words]
    return {" ".join(x) for x in itertools.product(*each)}


def core(text: str) -> str:
    """A part of a tree's place as the list knows it: no brackets, no doubt,
    no word that only says what kind ("Seward Co." is "seward")."""
    k = fold(key(text.strip(" []?!.")))
    words = k.split()
    return " ".join(words[:-1]) if len(words) > 1 and words[-1] in KINDS else k


def depth(w: str, up) -> int:
    return min((len(c) for c in up.get(w, [[]])), default=0)


def records_say(pile, alias, caps) -> dict[str, list[tuple[int, int, set, set]]]:
    """Each passage's own word on where it is: the places on the list its
    region fields name, and those its own-place fields (`city:`) and its
    title do, as (first line, last line, regions, own)."""
    out: dict[str, list[tuple[int, int, set, set]]] = {}

    def of(m) -> str:
        w = fold(key(m.group(1))) if m else ""
        return (
            alias[w]
            if w in alias and (w not in caps or caps[w].search(m.group(1)))
            else ""
        )

    for c in pile:
        lines = c["text"].splitlines()
        said = {x for x in (of(SAYS_REGION.match(ln)) for ln in lines) if x}
        own = {x for x in (of(SAYS_OWN.match(ln)) for ln in lines) if x}
        for ln in lines:  # and what its title names: "Gambier mini-rally - 2003"
            if ln.strip().lower().startswith("title:"):
                own |= {w for a, w in alias.items() if a not in caps
                        and people.as_word(a).search(ln.split(":", 1)[1])}  # fmt: skip
        out.setdefault(c["path"], []).append(
            (c["line"], c["line"] + len(lines) - 1, said, own)
        )
    return out


class Lists:
    """What reading a mention against the list needs: where each place is,
    its names and their forms, the short ones in capitals, each part's core."""

    def __init__(self, up, alias, caps):
        self.up, self.alias, self.caps = up, alias, caps
        self.cores: dict[str, set[str]] = {}
        for a, w in alias.items():
            self.cores.setdefault(core(a), set()).add(w)
        self.shown = {w: w for w in up}
        self.names: dict[str, list[re.Pattern]] = {}
        for a, w in alias.items():
            self.names.setdefault(w, []).append(people.as_word(a))

    def shown_of(self, w: str) -> str:
        return self.shown.get(w, w)

    def part(self, text: str, w: str) -> set[str]:
        """The places a part of a chain names that could hold w: on the
        list, a region shallower than w (a list of towns is no chain)."""
        t = ZIP.sub("", text.strip(" .!"))
        k = fold(key(t.strip(" []?")))
        if k in self.caps and not self.caps[k].search(t):
            return set()
        got = self.cores.get(core(t), set())
        return {r for r in got if depth(r, self.up) < depth(w, self.up)}


def heard(w: str, text: str, ls: Lists) -> tuple[list[list[set[str]]], bool]:
    """What a line says beside each mention of w: for each clause naming
    it, the places its other comma parts name; and whether the line hedges
    it ("prob. Milford?")."""
    clauses, unsure = [], False
    for clause in CLAUSE.split(fold(text)):
        parts = clause.split(",")
        mine = [
            i
            for i, x in enumerate(parts)
            if any(n.search(x) for n in ls.names.get(w, []))
        ]
        if not mine:
            continue
        for i in mine:
            for n in ls.names.get(w, []):
                for got in n.finditer(parts[i]):
                    unsure |= bool(HEDGE_BEFORE.search(parts[i][: got.start()]))
                    unsure |= bool(HEDGE_AFTER.match(parts[i][got.end() :]))
        clauses.append(
            [p for i, x in enumerate(parts) if i not in mine if (p := ls.part(x, w))]
        )
    return clauses, unsure


def verdict(w: str, parts: list[set[str]], up) -> tuple[list[str] | None, set[str]]:
    """The one of w's chains every part fits, or None and the places of the
    parts that fit none; a part naming w, or a place inside it, fits."""
    chains = up.get(w, [])
    parts = [
        P
        for P in parts
        if not any(r == w or any(w in c for c in up.get(r, [])) for r in P)
    ]
    fits = [c for c in chains if all(P & set(c) for P in parts)]
    if len(fits) == 1 and (parts or len(chains) == 1):
        return fits[0], set()
    if fits:
        return None, set()
    return None, set().union(*(P for P in parts if not any(P & set(c) for c in chains)))


def placed(
    w: str, m: dict, ls: Lists, says
) -> tuple[list[str] | None, set[str], bool, bool]:
    """Where a mention of a place on the list is: the one of its chains its
    record's word fits, its own record's region fields (where it is the
    record's own place) and the chain the line writes beside it; None where
    nothing tells two apart, and, where its word fits none, the places it
    names. And whether the record said anything of where it is, and whether
    the line isn't sure."""
    up = ls.up
    _, _, fields, own = next(
        (x for x in says.get(m["path"], []) if x[0] <= m["line"] <= x[1]),
        (0, 0, set(), set()),
    )
    fielded = [{r} for r in fields] if w in own else []
    clauses, unsure = heard(w, m["text"], ls)
    looks = [verdict(w, fielded + parts, up) for parts in clauses or [[]]]
    spoke = bool(fielded) or any(clauses)
    chosen = {tuple(c) for c, _ in looks if c is not None}
    if len(chosen) == 1 and all(c is not None for c, _ in looks):
        return list(chosen.pop()), set(), spoke, unsure
    if not chosen and all(o for _, o in looks):
        return None, set().union(*(o for _, o in looks)), spoke, unsure
    return None, set(), spoke, unsure


def inside_none(w: str, text: str, longer: list[str]) -> bool:
    """Whether a line names w apart from any longer name on the list that
    holds it: "Virginia" in "West Virginia" is no mention of Virginia."""
    t = text.casefold()
    for x in sorted(longer, key=len, reverse=True):
        t = re.sub(rf"(?<!\w){re.escape(x)}(?!\w)", " ", t)
    return re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t) is not None


def together(looks: list[tuple]) -> tuple[list[str] | None, set[str], bool, bool]:
    """Several mentions' word as one (a passage's, or a line's): the chain
    they all settle, the places they all name elsewhere, or neither."""
    chosen = {tuple(c) for c, *_ in looks if c is not None}
    spoke = any(x[2] for x in looks)
    unsure = any(x[3] for x in looks)
    speaking = [x for x in looks if x[2]] or looks
    if len(chosen) == 1 and all(c is not None for c, *_ in speaking):
        return list(chosen.pop()), set(), spoke, unsure
    if not chosen and speaking and all(x[1] for x in speaking):
        return None, set().union(*(x[1] for x in speaking)), spoke, unsure
    return None, set(), spoke, unsure


def within(found: dict[str, list[dict]], ls: Lists, says) -> dict[str, list[dict]]:
    """Each region's lines: its own, and every place's under it, once each;
    a mention whose region its record doesn't settle stays its place's."""
    out: dict[str, dict] = {}
    for w, ms in found.items():
        for m in ms:
            c = placed(w, m, ls, says)[0] or []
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


#: what follows a name a street is named for: "Lexington Ave", "Main St."
#: but not a saint's: "Baltimore St. Patrick's Day"
STREET = (
    r"\s+(?i:ave|avenue|st(?!\.?\s+[A-Z])|street|rd|road|blvd|boulevard|ln|lane"
    r"|pike|pkwy)\b"
)


def a_street(w: str, text: str) -> bool:
    """Whether the line writes the name only as a street's: "Lexington Ave
    is in NYC"."""
    text = fold(text)
    at = list(re.finditer(rf"(?i)(?<![\w.]){re.escape(w)}(?![\w])", text))
    return bool(at) and all(re.match(STREET, text[m.end() :]) for m in at)


def a_place_here(w: str, text: str) -> bool:
    """Whether the line can mean the place: it writes the name as a name,
    or lowercase where it writes nothing capitalized ("riding down from
    columbus lol") or after what a place follows ("Back in moab"); never
    only as a street's."""
    low = fold(text).lower()
    return not a_street(w, text) and (
        capital(w, text)
        or not any(ch.isupper() for ch in text)
        or bool(
            re.search(rf"\b(?:in|at|to|from|near|via)\s+{re.escape(w)}(?![\w])", low)
        )
    )


def capital(w: str, text: str) -> bool:
    """Whether the line writes the place as a name, not as a slug's words:
    a word of it capitalized, or in a script with no capitals."""
    words = set(re.findall(r"\w+", w))  # "u.s.a." is u, s and a
    return any(
        x[:1].isupper() or x.lower() == x.upper()
        for x in re.findall(r"\w+", text)
        if fold(x.lower()) in words
    )


def written(
    folder: Path, own: dict[str, list[dict]], ls: Lists, shown, pile, says
) -> int:
    """A file for each place on the list the files mention, a passage for
    each passage that does: where it is, the title of the record (or its
    line of most words), and the line that says so when that is another; a
    name said in several files, once. Where it is, as the record's own
    region fields settle it; where they don't, each region the list has it
    in, and where they name another, both, the list's and the record's."""
    up = ls.up
    spans = passages(pile)
    records_at = {
        (c["path"], c["line"])
        for c in pile
        if sum(bool(FIELDED.match(ln)) for ln in c["text"].splitlines()) >= 2
    }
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
        for (path, span), got in list(by_passage.items()):
            if span[2] or (path, span[0]) in records_at:
                continue  # a record, titled or of fields: one thing
            del by_passage[(path, span)]  # untitled, a tree's or a list's:
            prose = [m for m in got if not LINK.fullmatch(m["text"])] or got
            prose = [m for m in prose if capital(w, m["text"])] or prose
            for m in prose:  # each line its own, a bare path or link aside
                by_passage[(path, (m["line"], m["line"], ""))] = [m]
        blocks: dict[str, tuple[int, str]] = {}
        for (path, span), got in by_passage.items():
            c, other, spoke, unsure = together([placed(w, x, ls, says) for x in got])
            where = chain(w, up, shown, c)
            if other:  # "Gambier, in Ohio by the list, Ontario by the record"
                theirs = sorted(other, key=lambda r: (-max(map(len, up[r])), r))
                where = (f"{where} by the list, "
                         f"{', '.join(shown[r] for r in theirs)} by the record")  # fmt: skip
            prose = [
                m for m in got if "/" not in m["text"]
            ] or got  # not a path or link
            m = max(prose, key=lambda m: (capital(w, m["text"]),
                    len(kernel.words(m["text"])), -m["line"]))  # fmt: skip
            name = span[2] or m["text"]
            said = f", by “{m['text']}”" if span[2] and span[2] not in m["text"] else ""
            settled = 0 if spoke else 1 if c is not None else 2
            if blocks.get(name.casefold(), (3,))[0] <= settled:
                continue  # said already, as surely: a record's own word first
            blocks[name.casefold()] = (
                settled,
                (
                    f"{shown[w]}{' (not sure)' if unsure else ''}"
                    f"{', in ' + where if where else ''}: {name}{said}"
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


#: a part of a chain as a tree writes one: a name, or a short one in capitals
PART = re.compile(rf"^(?:{NAME}(?:-{NAME})*|[A-Z][A-Z.]{{1,4}})$")
#: a record's field: "group: Pride of Cleveland", "said_by: SweetPea"
FIELDED = re.compile(r"^\s*[A-Za-z_][\w -]{0,30}:\s+\S")
#: a line that is only a path or a link: "2003/06/temecula"
LINK = re.compile(r"\S*/\S*")
#: a place a part ends in: "born 12 MAR 1871 in Milford", "died in USA"
TAIL = re.compile(rf"(?P<t>{NAME}|\b[A-Z][A-Z.]{{1,4}})$")
#: what comes before a place a chain starts with: "in USA, Nebraska, …"
LEADS = re.compile(r"\b(?i:in|at|near|of|from)\s+$|^\s*\d+\s+PLAC\s+$")


def canon(text: str) -> str:
    """A part's name with its short words written long: "Seward Co." and
    "Seward County" are one; "Seward Twp." is its township, not the county."""
    words = fold(key(text.strip(" []?!."))).split()
    return " ".join(next((f[0] for f in FORMS if w in f), w) for w in words)


def chains_written(pile: list[dict], known: set[str]) -> list[list[str]]:
    """Each chain the files write a place in, as written, in the order
    written: from a place already known, each part after its comma that is
    a name, a short one in capitals or a county ("Seward Co."), doubt and
    zip codes aside, to the first that isn't; and, before it, the parts
    back to one a place is said to be in ("died in USA, Nebraska, Lincoln").
    One of a single place is no chain."""
    known = {fold(k) for k in known}
    out = []
    for c in pile:
        if Path(c["path"]).suffix.lower() in people.CODE:
            continue
        for line in c["text"].splitlines():
            for clause in CLAUSE.split(line):
                if len(re.findall(r",[^\s\d]", clause)) >= 2:
                    continue  # "Deb K,Columbus,OH,PX200": a table's row
                raw = clause.split(",")
                parts = [ZIP.sub("", x.strip(" []?!.")).strip() for x in raw]

                def whole(y: str) -> bool:
                    return bool(PART.match(y) or PART.match(y.rstrip(".")))

                for i, x in enumerate(parts):
                    tail = TAIL.search(x)
                    if not (tail and fold(key(tail["t"])) in known):
                        continue
                    got = [tail["t"]]
                    for y in parts[i + 1 :]:
                        if y and not whole(y):
                            if re.match(r"(?i)(?:and|or|&)\b", y):
                                got = []  # "Manila, La Union, and Vigan": a list
                            break
                        got += [y] if y else []  # "[Milford], , Nebraska"
                    if tail.start() == 0 and i > 0:  # back to "in USA"
                        back, k = [], i - 1
                        while k > 0 and whole(parts[k]):
                            back.insert(0, parts[k])
                            k -= 1
                        first = TAIL.search(parts[k])
                        if first and LEADS.search(parts[k][: first.start()]):
                            got = [first["t"], *back, *got]
                    if len(got) > 1:
                        out.append(got)
                    break
    return out


def drafted(pile: list[dict], known: set[str], ls: Lists | None) -> list[str]:
    """A regions list drafted from the chains the files write, biggest
    first, each spelling of one place after its ' = '; with a list, only
    what it lacks, under the places it has. A chain is taken smallest first,
    as a tree writes one, unless the others put its places the other way
    round. And the places seen in no chain, so none is left out unsaid."""
    named = {**(ls.alias if ls else {})}

    def who(x: str) -> str:  # a place on the list by any of its names
        got = named.get(fold(key(x.strip(" []?!."))))
        by_core = ls.cores.get(core(x), set()) if ls else set()
        return got or (next(iter(by_core)) if len(by_core) == 1 else canon(x))

    chains = chains_written(pile, known)
    rank: dict[str, list[float]] = {}  # 0 the small end, 1 the big
    for got in chains:
        for n, x in enumerate(got):
            rank.setdefault(who(x), []).append(n / (len(got) - 1))
    tree: dict = {}
    spelled: dict[str, dict[str, int]] = {}
    for got in chains:
        lean = 0.0  # where the other chains put its places, this one aside
        for n, x in enumerate(got):
            here = n / (len(got) - 1)
            others = list(rank[who(x)])
            others.remove(here)
            if others:
                lean += (sum(others) / len(others) - 0.5) * (here - 0.5)
        if ls and ls.up:  # the list knows which holds which
            first, last = who(got[0]), who(got[-1])
            lean = -1 if any(first in c for c in ls.up.get(last, [])) else lean
        got = list(reversed(got)) if lean >= 0 else got  # biggest first now
        top = who(got[0])
        if ls and len(ls.up.get(top, [])) == 1:  # under the list's own regions
            got = [ls.shown_of(r) for r in reversed(ls.up[top][0])] + got
        node = tree
        for x in got:
            k = who(x)
            spelled.setdefault(k, {})
            spelled[k][x] = spelled[k].get(x, 0) + 1
            node = node.setdefault(k, {})
    have = set(ls.up) if ls else set()

    def lines(node: dict, depth: int, new_above: bool = False) -> list[str]:
        out = []
        for k in sorted(
            node, key=lambda k: max(spelled[k], key=spelled[k].get).lower()
        ):
            below = lines(node[k], depth + 1, k not in have)
            if k in have and not below and not new_above:
                continue  # known, and under nothing new
            ways = sorted(spelled[k], key=lambda x: (-spelled[k][x], x))
            note = "  # on your list" if k in have else ""
            out.append("  " * depth + " = ".join(ways) + note)
            out += below
        return out

    out = lines(tree, 0)
    alone = sorted({who(w) for w in known} - set(spelled) - have)
    if alone:
        out += ["", "# seen as places, in no chain: where is each?"]
        out += [people.shown(w) for w in alone]
    near = spelled_near(pile, ls) if ls else []
    if near:
        out += ["", "# written nearly as a place on your list: the same place?"]
        out += near
    return out


def spelled_near(pile: list[dict], ls: Lists) -> list[str]:
    """Each word of six letters or more written as a name and spelled within
    a letter or two of a place on the list, as a scan or a hurried hand
    writes one: "Co1umbus", "Cincinatti". Not the place's own possessive
    ("Toronto's") or its people's word ("Canadian", "Argentine"). The place
    it is near after its '#', and where it is."""
    ones = sorted(w for w in ls.alias if " " not in w and len(w) >= 5)
    out, seen = [], set()
    for c in pile:
        if Path(c["path"]).suffix.lower() in people.CODE:
            continue
        for n, line in enumerate(c["text"].splitlines(), c["line"]):
            for x in re.findall(r"\b[A-Z][\w'’]{5,}", line):
                k = fold(re.sub(r"['’]s$", "", x).lower())
                if k in seen or k in ls.alias or not re.search(r"[a-z]", x):
                    continue
                seen.add(k)
                got = difflib.get_close_matches(k, ones, n=1, cutoff=0.8)
                if got and not (
                    k.endswith(("an", "ine", "ese", "ish"))
                    and k[: len(got[0]) - 2] == got[0][:-2]
                ):  # "Canadian" is Canada's people, not a spelling of it
                    place = ls.shown.get(ls.alias[got[0]], got[0])
                    out.append(f"{x}  # {place}? ({c['path']}:{n})")
    return out


#: what comes before a thing a place holds or gives: "the Gambier patch"
OWNER = r"(?i:the|a|an|our|this|that|my|his|her|their)"
#: what puts a thing in a place, after it: "the Liberty Bell in Philadelphia"
IN = r"(?i:in|at|from|near|outside)"
#: what says where a thing was, and ends its name: "a scooter rally held in
#: Moab", "takes place in", "appears to be"
WAS = frozenset(
    "held hosted located based staged run organized organised scheduled set"
    " takes took take taking happening happened appears appeared is was were"
    " that which who".split()
)
#: a word that only points at the place, or back: "the Oak Glen area",
#: "the same as last year in Gambier"
AREA = frozenset(
    "area region vicinity outskirts same other rest one ones best first last"
    " next whole".split()
)
#: a word that, capitalized, is someone, not a landmark: "Everyone in Paris"
SOMEONE = frozenset(
    "everyone everybody someone somebody anyone anybody nobody people"
    " friends members riders we they i you he she it".split()
)


def things_at(w: str, ms: list[dict], pats: list[re.Pattern], known) -> list[dict]:
    """Each thing the files write as a place's, a row a line: its own name
    before or after it ("the Eiffel Tower in Paris", "Big Ben in London",
    "Seattle's Space Needle"), or a thing it gives its name to ("the
    Gambier patch", "a Philly cheesesteak"), or one from it ("the trophy
    from Gambier"). No place, person or someone is a thing."""
    out = []
    for m in ms:
        text, got = fold(m["text"]), []
        for pat in pats:
            for hit in pat.finditer(text):
                before, after = text[: hit.start()], text[hit.end() :]
                if own := re.match(r"['’]s?\s+", after):  # Seattle's Space Needle
                    rest = after[own.end() :]
                    name = re.match(NAME, rest)
                    got.append(name.group() if name else people.thing(rest) or "")
                if re.search(rf"\b{OWNER}\s+$", before) and not own:
                    got.append(people.thing(after.lstrip()) or "")  # the Gambier patch
                if put := re.search(rf"(?:(?<=\s)|^){IN}\s+(?:the\s+)?$", before):
                    lead = before[: put.start()]
                    name = re.search(rf"(?P<n>{NAME})\s*$", lead)
                    if name and put.group().split()[0].lower() in ("in", "at"):
                        n = re.split(r"(?i)(?:^|\s)(?:the|a|an)\s", name["n"])[-1]
                        got.append(n)  # Big Ben in London; "Saw the Statue …"
                    elif thing := re.search(
                        rf"\b{OWNER}\s+(?P<t>(?:[\w'’.-]+\s+){{0,3}}?[\w'’.-]+)\s*$",
                        lead,
                    ):
                        got.append(people.thing(thing["t"]) or "")  # the trophy from
        seen = set()
        for t in got:
            words = t.strip(" .,;:!?").split()
            cut = next(  # "Held in …" too, but not "Blister Run"
                (i for i, x in enumerate(words)
                 if x.lower() in WAS and (x.islower() or not i)),
                len(words),
            )  # fmt: skip
            t = " ".join(words[:cut])  # "scooter rally held" is the rally
            k = fold(key(t))
            if k and (
                k in AREA
                or (k.split()[0].isdigit() and not t.split()[-1][:1].isupper())
                or (" " not in k and k.endswith(("ing", "ed")))
            ):
                continue  # "area", "1390 photos" (but "1964 Vespa"), "Scooting"
            if (
                not t
                or k in seen
                or k in known
                or k in SOMEONE
                or k in KINDS
                or k.split()[0] in people.STOPS
            ):
                continue
            seen.add(k)
            out.append({**m, "thing": t})
    return out


def places_said(n: int) -> str:
    return "place" if n == 1 else "places"


def whose(name: str) -> str:
    """A place's name, as its things are: "Paris's", "United States'"."""
    return name + ("'" if name.endswith("s") else "'s")


def show_things(found, alias, caps, ls, shown, args, as_json) -> int:
    """--things: what the files write as each place's, or, with WHERE, as
    its and the places' inside it, each with where it is."""
    named = {w: shown.get(w, people.shown(w)) for w in found}
    known = set(alias) | set(found)

    def pats(w: str) -> list[re.Pattern]:
        mine = [a for a, x in alias.items() if x == w] or [w]
        return [caps[a] if a in caps else people.as_word(a) for a in mine]

    places_ = list(found)
    if args:
        where = fold(key(args[0]))
        where = alias.get(where, where)
        if where not in found and where not in ls.up:
            said = f'No place your files name answers to "{args[0]}".'
            print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
            return kernel.ESCALATE
        named.setdefault(where, shown.get(where, people.shown(where)))
        found = {where: [], **found}  # a region named only by its places'
        places_ = [where] + [
            w for w in found if any(where in c for c in ls.up.get(w, []))
        ]
    held = {w: rs for w in places_ if (rs := things_at(w, found[w], pats(w), known))}
    if not held:
        said = "No thing your files write as " + (
            f"{whose(named[places_[0]])}." if args else "any place's."
        )
        print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    order = sorted(held, key=lambda w: (-len({r["thing"].lower() for r in held[w]}), w))
    if as_json:
        groups = [{"name": named[w],
                   "rows": [{"where": f"{r['path']}:{r['line']}",
                             "what": f"{r['thing']}  {r['text'][:100]}"} for r in held[w]]}
                  for w in order]  # fmt: skip
        said = f"{len(groups)} {places_said(len(groups))} with things your files write as theirs"
        print(json.dumps({"addon": "place-names", "state": "populated", "said": said,
                          "groups": groups}, ensure_ascii=False))  # fmt: skip
        return kernel.ALIVE
    if args:
        rows = [(r, w) for w in order for r in held[w]]
        by: dict[str, list] = {}
        for r, w in rows:
            by.setdefault(r["thing"].lower(), []).append((r, w))
        width = max(len(v[0][0]["thing"]) for v in by.values())
        for _, rs in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            r, w = rs[0]
            at = f"  ({named[w]})" if w != places_[0] else ""
            cites = ", ".join(f"{x['path']}:{x['line']}" for x, _ in rs[:3])
            more = f" and {len(rs) - 3} more" if len(rs) > 3 else ""
            print(f"{len(rs):>5}  {r['thing']:<{width}}  {cites}{more}{at}")
        n = len(by)
        print(f"{n} thing{'s' if n != 1 else ''} your files write as "
              f"{whose(named[places_[0]])}, or a place's in it")  # fmt: skip
        return kernel.ALIVE
    width = max(len(named[w]) for w in order)
    for w in order:
        kinds: dict[str, str] = {}
        for r in held[w]:
            kinds.setdefault(r["thing"].lower(), r["thing"])
        print(f"  {named[w]:<{width}}  {', '.join(kinds.values())}")
    print(
        f"{len(order)} {places_said(len(order))} with things your files write as theirs"
    )
    return kernel.ALIVE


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
    as_json, draft, owned = "--json" in argv, "--draft" in argv, "--things" in argv
    flags = ("--json", "--draft", "--things")
    opts, args, it = {}, [], iter(a for a in argv if a not in flags)
    for a in it:
        if a in ("--box", "--at", "--regions", "--to", "--lang"):
            if a in opts:
                args.append(a)
            opts[a] = next(it, "")
        else:
            args.append(a)
    if (
        not opts.get("--box")
        or "" in (opts.get(x) for x in ("--at", "--regions", "--to", "--lang"))
        or ("--to" in opts and "--regions" not in opts)
        or (draft and (as_json or args or "--to" in opts))
        or (owned and (draft or "--to" in opts))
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
    SMALLS.clear()  # this run's languages, none of a run before
    try:
        SMALLS.update(languages(opts.get("--lang", "")))
    except (OSError, UnicodeDecodeError, ValueError, AttributeError) as e:
        print(f"refused: --lang {opts['--lang']}: {e}", file=sys.stderr)
        return kernel.REFUSED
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
    written_as = pile
    if up:  # accents aside, on the list's side and the files'
        pile = [{**c, "text": fold(c["text"])} for c in pile]
    names = places(pile) | {w for w in alias if w in caps or as_name(pile, w)}
    if not names:
        said = "No name in your folder is written the way a place is."
        print(json.dumps(nowhere(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    found = people.mentions(pile, names)
    if up:  # each line as the file writes it
        lines = {(p, n): ln.strip() for p, rows in people.file_lines(written_as).items()
                 for n, ln in rows}  # fmt: skip
        for ms in found.values():
            for m in ms:
                m["text"] = lines.get((m["path"], m["line"]), m["text"])
    for w in found:  # "paris down the route", "Lexington Ave"
        found[w] = [m for m in found[w] if a_place_here(w, m["text"])]
    for w, shape in caps.items():
        if w in found:
            found[w] = [m for m in found[w] if shape.search(m["text"])]
    for w in [w for w in found if w in alias]:  # "West Virginia" isn't Virginia
        longer = [x for x in alias if x != w and re.search(rf"\b{re.escape(w)}\b", x)]
        found[w] = [m for m in found[w] if inside_none(w, fold(m["text"]), longer)]
    for w in [w for w in found if alias.get(w, w) != w]:  # "CA" is California
        found.setdefault(alias[w], []).extend(found.pop(w))
    found = {w: ms for w, ms in found.items() if ms or w not in alias}
    says = records_say(pile, alias, caps) if up else {}
    ls = Lists(up, alias, caps)
    ls.shown.update(shown)
    if owned:
        return show_things(found, alias, caps, ls, shown, args, as_json)
    if draft:
        out = drafted(written_as, {w for w in found if found[w]}, ls if up else None)
        print(
            "\n".join(out)
            if out
            else "Nothing to add: every place seen is on the list."
        )
        return kernel.ALIVE if out else kernel.ESCALATE
    if "--to" in opts:
        n = written(folder, found, ls, shown, written_as, says)
        print(f"wrote {n} place{'s' if n != 1 else ''} on the list to {opts['--to']}")
        return kernel.ALIVE if n else kernel.ESCALATE
    if up:
        found = {**found, **within(found, ls, says)}
    at = located(names, recs)
    file = Path(opts.get("--at", "")).name
    if args:
        where = fold(key(args[0]))
        where = alias.get(where, where)  # "Philly", if the list says so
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
        heard_ = [placed(w, m, ls, says) for m in found[w]]
        n = sum(1 for x in heard_ if x[1])
        if n:
            inside[w] += f"; {n} line{'s' if n != 1 else ''} the record puts elsewhere"
        n = sum(1 for x in heard_ if x[3])
        if n:
            inside[w] += f"; {n} line{'s' if n != 1 else ''} not sure"
    for line in roster(found, at, inside, shown):
        print(line)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
