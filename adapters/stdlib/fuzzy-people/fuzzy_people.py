"""fuzzy_people.py: Names in your files that may be one person (Hazel, Aunt Hazel, Hazel Acorn), births weighed with their doubt; you seal which are. Python 3.9+.

    python adapters/stdlib/fuzzy-people/fuzzy_people.py find  --box DIR [--to FILE]
    python adapters/stdlib/fuzzy-people/fuzzy_people.py apart --box DIR --names "NAME; NAME" --said-by WHO [--now TS]

`find` reads the box's files and says which of the names they use may be
one person, and why: a first name only one full name has, a name with a
family word or a title before it, an initial for a first name, a maiden
name written beside a married one (née), and a name spelled two ways (an
accent, or one letter, with the rest agreeing). A birth written beside a
name ("born 1902", "b. about 1900", "(1902-1979)") is read with its doubt,
as fuzzy-dates reads it, and two names whose births can't meet are never
put together: they are said to be two people. One name with two births that
can't meet is said to be two people of one name.

Nothing is decided here. `--to FILE` writes the suggestions as
consent-register's `known --from` file, a person a line and the other names
they go by; the keeper cuts what isn't so and gives it to `known`, whose
listing they seal. A pair the keeper says is two people is sealed with
`apart`, and never suggested again; nor is a pair a sealed listing already
holds.

Exit codes, the kernel's: 0 found, or written; 42 nothing to suggest, or
`apart` waiting on the seal; 2 refused.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
for _dep in ("people", "fuzzy-dates", "consent-register", "place-names"):
    sys.path.insert(0, str(HERE.parent / _dep))
import consent_register as cr  # noqa: E402
import fuzzy_dates  # noqa: E402
import kernel  # noqa: E402
import people  # noqa: E402
import place_names  # noqa: E402

USAGE = (
    "usage: fuzzy_people.py find --box DIR [--to FILE] | "
    'apart --box DIR --names "NAME; NAME" --said-by WHO [--now TS]'
)
ROOT = "fuzzy-people/apart/"
APART = ("Names", "Said by")
#: years either side of a birth said with doubt ("about 1900", "1900?")
MARGIN = 5
WORD = r"[A-ZÀ-Ö][a-zà-öø-ÿ'’]+"
INITIAL = r"[A-Z]\."
#: a run of capitalised words, the first maybe an initial: a name is two or
#: three of them, never part of a longer run (a list of names, a heading)
FULL = re.compile(rf"(?<![\w.'’-])(?:{INITIAL}|{WORD})(?:[ \t]+{WORD})+(?![\w'’-])")
#: the family words and titles a name is written after
TITLES = (
    "aunt auntie uncle cousin grandma grandpa granny gran grandmother "
    "grandfather nana nan grandad granddad mr mrs miss ms dr sister brother"
).split()
TITLED = re.compile(
    rf"(?<![\w'’-])(?P<title>(?i:{'|'.join(TITLES)}))\.?[ \t]+(?P<name>{WORD}(?:[ \t]+{WORD})?)(?![\w'’-])"
)
#: what a family calls someone, never the first word of a full name ("Dad Weds")
FAMILY = "dad daddy mum mummy mom mommy mother father mama papa ma pa".split()
#: what never ends or fills a person's name: "I'm" after a name, a month's or a
#: weekday's short form, and the words that make a name a business's or a place's
NOT_A_NAME = frozenset(
    "i'm i’m i'll i’ll i've i’ve i'd i’d "
    "jan feb mar apr jun jul aug sep sept oct nov dec mon tue tues wed thu thurs fri "
    "sat sun inc ltd llc co corp company bank fund health bookkeeping club society "
    "church school hospital street road avenue lane county city park hall group "
    "services trust".split()
)
NEE = re.compile(rf"^\s*\(?\s*(?:née|nee)\s+(?P<maiden>{WORD})")
#: what follows a name to give its birth: born or b., or (1902-1979)
BORN = re.compile(
    r"^[^.;!?]{0,40}?\b(?:born|b\.)\s+(?:in\s+)?(?:the\s+)?", re.IGNORECASE
)
SPAN = re.compile(r"^\s*\(\s*(?P<year>[12]\d{3})\s*[-–—]\s*(?:[12]\d{3})?\s*\)")
TREE = re.compile(r"^\s*\(@[^@]+@\)")
EXACT = re.compile(r"(?P<year>[12]\d{3})(?!\d)")


def fold(name: str) -> str:
    """A name with its accents, case and spacing aside: Lacépède, LACEPEDE."""
    bare = unicodedata.normalize("NFKD", name)
    bare = "".join(c for c in bare if not unicodedata.combining(c))
    return " ".join(bare.split()).casefold()


def one_off(a: str, b: str) -> bool:
    """A and B differ by one letter added, dropped or changed."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1 :] == short for i in range(len(long_)))


def span(read: str) -> tuple[int | None, int | None] | None:
    """The years a birth read in EDTF may be, doubt and all; None for one
    with no year to go by ('XX79', a month only)."""
    if "/" in read:
        lo, hi = read.split("/")
        lo = None if lo in ("", "..") else int(re.match(r"-?\d{4}", lo).group())
        hi = None if hi in ("", "..") else int(re.match(r"-?\d{4}", hi).group())
        return lo, hi
    if read.startswith("X"):
        return None
    year = re.match(r"-?\d{3}[\dX]", read).group()  # "-0449" is 450 BC
    if year.endswith("X"):
        return int(year[:-1] + "0"), int(year[:-1] + "9")
    y = int(year)
    if read.endswith(("~", "?")):
        return y - MARGIN, y + MARGIN
    return y, y


def meet(a: tuple, b: tuple) -> bool:
    """Two spans share a year (None is open)."""
    return (a[0] is None or b[1] is None or a[0] <= b[1]) and (
        b[0] is None or a[1] is None or b[0] <= a[1]
    )


def said(text: str) -> str:
    """The words of a birth as written, from born or b. on."""
    return " ".join(re.split(r"(?i)\b(?=born\b|b\.)", text, maxsplit=1)[-1].split())


def birth_after(rest: str) -> tuple[str, str] | None:
    """(EDTF, the words as written) of the birth the text after a name
    gives, or None."""
    if got := SPAN.match(rest):
        return got["year"], got.group().strip(" ()")
    if got := TREE.match(rest):
        rest = rest[got.end() :]
    got = BORN.match(rest)
    if got is None:
        return None
    after = rest[got.end() :]
    for kind, shape in fuzzy_dates.SHAPES:
        m = shape.match(after)
        if m and kind not in ("sometime", "season2", "year2"):
            return fuzzy_dates.edtf(kind, m), said(got.group() + m.group())
    if m := EXACT.match(after):
        return m["year"], said(got.group() + m.group())
    return None


class Names:
    """Every name the files use for a person, where first, and each birth
    written beside it."""

    def __init__(self) -> None:
        self.at: dict[str, str] = {}
        self.form: dict[str, str] = {}
        self.births: dict[str, list[tuple[tuple, str, str]]] = {}
        self.titled: dict[str, str] = {}
        self.maiden: dict[str, str] = {}

    def add(self, name: str, where: str) -> str:
        key = fold(name)
        self.form.setdefault(key, " ".join(name.split()))
        self.at.setdefault(key, where)
        self.births.setdefault(key, [])
        return key

    def born(self, key: str, rest: str, where: str) -> None:
        got = birth_after(rest)
        if got and (s := span(got[0])) is not None:
            self.births[key].append((s, got[1], where))


def nobody(words: list[str]) -> bool:
    return any(
        w.lower() in people.NEVER
        or w.lower() in kernel.FUNCTION
        or w.lower() in TITLES
        or w.lower() in FAMILY
        or w.lower() in NOT_A_NAME
        for w in words
    )


def gathered(pile: list[dict]) -> Names:
    """The names: each person the people add-on finds; each run of two or
    three capitalised words that starts with one, or has a birth after it;
    each name written after a family word or a title; a maiden name."""
    where = place_names.places(pile)
    found = people.persons(pile) - where
    single = {w for w in found if " " not in w}
    ns = Names()
    for path, rows in people.file_lines(pile).items():
        if Path(path).suffix.lower() in people.CODE:
            continue
        for n, line in rows:
            where = f"{path}:{n}"
            taken: set[int] = set()
            for m in TITLED.finditer(line):
                parts = m["name"].split()
                if nobody(parts):
                    continue
                key = ns.add(f"{m['title'].capitalize()} {m['name']}", where)
                ns.titled[key] = fold(m["name"])
                ns.born(key, line[m.end() :], where)
                taken |= set(range(m.start(), m.end()))
            for m in FULL.finditer(line):
                parts = m.group().split()
                if taken & set(range(m.start(), m.end())) or nobody(parts):
                    continue
                if fold(m.group()) in where or parts[0].lower() in where:
                    continue  # a place, or named for one (Seward Independent)
                if len(parts) > 3 or (
                    len(parts) == 3 and all(p.lower() in single for p in parts)
                ):
                    continue  # a list of names, or a heading, not one name
                rest = line[m.end() :]
                if not (
                    {parts[0].lower(), parts[-1].lower()} & single
                    or birth_after(rest)
                    or NEE.match(rest)
                ):
                    if not parts[0].endswith("."):
                        continue
                key = ns.add(m.group(), where)
                ns.born(key, rest, where)
                if nee := NEE.match(rest):
                    ns.maiden[key] = fold(f"{parts[0]} {nee['maiden']}")
                    ns.add(f"{parts[0]} {nee['maiden']}", where)
            for w in single & set(kernel.words(line)):
                ns.add(people.shown(w), where)
    return ns


def links(ns: Names) -> tuple[list[tuple[str, str, str]], list[str]]:
    """(a, b, why) for each two names that may be one person, and the names
    that could be any of several (a first name two full names have)."""
    fulls = [k for k in ns.form if " " in k and k not in ns.titled]
    out, which = [], []

    def by_first(first: str) -> list[str]:
        return sorted(k for k in fulls if k.split()[0] == first)

    for k in ns.form:
        if " " in k or k in ns.titled:
            continue
        have = by_first(k)
        if len(have) == 1:
            out.append((have[0], k, f"only {ns.form[have[0]]} has that first name"))
        elif have:
            which.append((ns.form[k], [ns.form[h] for h in have], ns.at[k]))
    for k, bare in ns.titled.items():
        title = ns.form[k].split()[0]
        if bare in ns.form:
            out.append((bare, k, f"{ns.form[bare]}, with {title} before"))
        elif len(have := by_first(bare)) == 1:
            out.append((have[0], k, f"{ns.form[k][len(title) + 1 :]}, with {title} before; "
                                    f"only {ns.form[have[0]]} has that first name"))  # fmt: skip
    for k in fulls:
        first, last = k.split()[0], k.split()[-1]
        if first.endswith("."):
            have = [f for f in fulls if f.split()[-1] == last and f != k
                    and f.split()[0][0] == first[0] and not f.split()[0].endswith(".")]  # fmt: skip
            if len(have) == 1:
                out.append(
                    (
                        have[0],
                        k,
                        f"{ns.form[k].split()[0]} for {ns.form[have[0]].split()[0]}",
                    )
                )
    for k, maiden in ns.maiden.items():
        out.append((maiden, k, f"née {ns.form[maiden].split()[-1]}, as written"))
    keys = sorted(ns.form)
    for i, a in enumerate(keys):
        for b in keys[i + 1 :]:
            pa, pb = a.split(), b.split()
            if a in ns.titled or b in ns.titled or len(pa) != len(pb) or len(pa) < 2:
                continue
            if pa[-1] == pb[-1] and len(pa[0]) >= 4 and pa[0][0] == pb[0][0] \
                    and one_off(pa[0], pb[0]):  # fmt: skip
                out.append((a, b, "one letter apart, the surname the same"))
            elif pa[0] == pb[0] and len(pa[-1]) >= 5 and one_off(pa[-1], pb[-1]):
                out.append((a, b, "one letter apart, the first name the same"))
    return out, which


def accents(pile: list[dict], ns: Names) -> list[str]:
    """Names the files write two ways, an accent apart."""
    seen: dict[str, set[str]] = {}
    for c in pile:
        for m in FULL.finditer(c["text"]):
            if fold(m.group()) in ns.form:
                seen.setdefault(fold(m.group()), set()).add(" ".join(m.group().split()))
        for m in re.finditer(rf"(?<![\w'’-]){WORD}(?![\w'’-])", c["text"]):
            if fold(m.group()) in ns.form:
                seen.setdefault(fold(m.group()), set()).add(m.group())
    return [" · ".join(sorted(v)) for k, v in sorted(seen.items()) if len(v) > 1]


def opened(o: dict) -> tuple[Path, dict, list[dict]] | str:
    box = Path(o["--box"]).resolve()
    if not (box / "kernel.json").is_file():
        return f"{box} is not a box"
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return "the box's record is broken: " + "; ".join(breaks)
    return box, kernel.config(box), rows


def records(box: Path, rows: list[dict]) -> list[dict]:
    """Every `apart` proposed that passed the door, with its seal (None while
    it waits, or once it no longer stands)."""
    good = kernel.sealed(box, rows)
    out = []
    for r in rows:
        if r["kind"] != "proposal" or r.get("verdict") != "pass":
            continue
        subj = r["subject"]
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(prop, dict) or not str(prop.get("path", "")).startswith(ROOT):
            continue
        got = cr.fields(prop.get("data", ""), (*APART, cr.SALT))
        if kernel.subject_of(prop) != subj or set(got) - {cr.SALT} != set(APART):
            continue
        seal = good.get(subj)
        if seal is not None and kernel.standing(box, rows, subj, seal)[2] is not None:
            seal = None
        out.append({**got, "subject": subj, "seal": seal})
    return out


def settled(box: Path, rows: list[dict]) -> tuple[list[set[str]], set[frozenset]]:
    """What the keeper has sealed: each listing's names (one person), and
    each pair said to be two people."""
    lists = [{fold(n) for n in cr.names_of(k)}
             for k in cr.grants(box, rows, read=cr.parse_known) if k["seal"]]  # fmt: skip
    apart = {frozenset(fold(n) for n in a["Names"].split("; "))
             for a in records(box, rows) if a["seal"]}  # fmt: skip
    return lists, apart


def births_of(ns: Names, group: set[str]) -> list[tuple[tuple, str, str, str]]:
    return [
        (s, said, where, k) for k in sorted(group) for s, said, where in ns.births[k]
    ]


def grouped(ns: Names, ls: list, lists: list[set[str]], apart: set[frozenset]) -> dict:
    """The links joined into groups, never across births that can't meet."""
    head = {k: k for k in ns.form}

    def top(k: str) -> str:
        while head[k] != k:
            k = head[k]
        return k

    members = {k: {k} for k in ns.form}
    why: dict[str, list[str]] = {k: [] for k in ns.form}
    fits: dict[str, list[str]] = {k: [] for k in ns.form}
    cant, held = [], 0
    for a, b, because in ls:
        if frozenset((a, b)) in apart:
            continue
        if any(a in names and b in names for names in lists):
            held += 1
            continue
        ra, rb = top(a), top(b)
        if ra == rb:
            continue
        ba, bb = births_of(ns, members[ra]), births_of(ns, members[rb])
        clash = next(((x, y) for x in ba for y in bb if not meet(x[0], y[0])), None)
        if clash:
            x, y = clash
            cant.append(f"{ns.form[x[3]]} ({x[1]}, {x[2]}) and {ns.form[y[3]]} "
                        f"({y[1]}, {y[2]}): their births can't meet")  # fmt: skip
            continue
        if ba and bb:
            fits[ra].append(f"{ba[0][1]} ({ba[0][2]}) fits {bb[0][1]} ({bb[0][2]})")
        head[rb] = ra
        members[ra] |= members.pop(rb)
        why[ra] += why.pop(rb) + [f"{ns.form[b]}: {because} ({ns.at[b]})"]
        fits[ra] += fits.pop(rb)
    groups = []
    for r, ms in members.items():
        if len(ms) < 2:
            continue
        lead = max(ms, key=lambda k: (k not in ns.titled, len(k.split()), len(k), k))
        rest = sorted(ms - {lead}, key=lambda k: (k in ns.titled, -len(k.split()), k))
        groups.append({"names": [ns.form[lead]] + [ns.form[k] for k in rest],
                       "at": [ns.at[lead]] + [ns.at[k] for k in rest],
                       "why": why[r], "fits": fits[r]})  # fmt: skip
    twice = []
    for k, bs in ns.births.items():
        if any(not meet(x[0], y[0]) for x in bs for y in bs):
            twice.append(f"{ns.form[k]}: " + ", ".join(f"{s} ({w})" for _, s, w in bs))
    return {"groups": sorted(groups, key=lambda g: fold(g["names"][0])), "cant": cant,
            "twice": twice, "held": held}  # fmt: skip


def file_of(groups: list[dict]) -> str:
    out = [
        "# Names that may each be one person, from fuzzy-people. A line is a",
        "# person and the other names they go by, by ';'. Cut a name that is",
        "# someone else, and a line that isn't one person; then give this file",
        "# to consent-register's known --from, and seal what it proposes.",
        "# No birth year is written here: add `born YEAR` only from a record",
        "# you trust, since a listing born long ago counts as one who has died.",
    ]
    for g in groups:
        out += ["", *(f"# {w}" for w in g["why"] + g["fits"]), "; ".join(g["names"])]
    return "\n".join(out) + "\n"


def suggested(box: Path, rows: list[dict], pile: list[dict]) -> dict:
    """Everything find says, as data: the groups that may each be one person
    (names, where each is first, why, births that fit), pairs that can't be,
    names with two births, (first name, the full names it could be, where),
    and names written two ways; none the keeper's seals settled."""
    ns = gathered(pile)
    ls, which = links(ns)
    lists, apart = settled(box, rows)
    return {
        **grouped(ns, ls, lists, apart),
        "which": which,
        "spelled": accents(pile, ns),
    }


def find(box: Path, cfg: dict, rows: list[dict], to: str | None) -> int:
    got = suggested(box, rows, kernel.pile_of_box(cfg))
    which, two = got["which"], got["spelled"]
    lines = []
    for g in got["groups"]:
        lines.append(f"maybe one  {'; '.join(g['names'])}")
        lines += [f"           {w}" for w in g["why"] + g["fits"]]
    lines += [f"not one    {c}" for c in got["cant"]]
    lines += [f"two named  {t}" for t in got["twice"]]
    lines += [f"which      {w}: {' or '.join(opts)}" for w, opts, _ in which]
    lines += [f"spelled    {s}" for s in two]
    if not lines:
        print(
            "nothing to suggest: no two names here look like one person",
            file=sys.stderr,
        )
        return kernel.ESCALATE
    print("\n".join(lines))
    tail = f"{len(got['groups'])} may each be one person"
    if got["held"]:
        tail += f"; {got['held']} already listed by a seal"
    print(tail)
    if to is not None:
        out = Path(to)
        if not out.parent.is_dir():
            return cr.refuse(f"{out.parent} is not a folder")
        out.write_text(file_of(got["groups"]), encoding="utf-8")
        print(
            f"wrote {out}: give it to consent-register's known --from, once it's right"
        )
    return kernel.ALIVE


def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def part(box: Path, rows: list[dict], names: str, said_by: str, ts: str) -> int:
    """The keeper's word that two names are two people, put to their seal."""
    two = [" ".join(n.split()) for n in names.split(";")]
    if len(two) != 2 or not all(two) or fold(two[0]) == fold(two[1]):
        return cr.refuse('--names gives two different names, by ";"')
    two.sort(key=fold)
    if frozenset(map(fold, two)) in settled(box, rows)[1]:
        print(f"standing {two[0]} and {two[1]}, two people already")
        return kernel.ALIVE
    rec = cr.salted({"Names": "; ".join(two), "Said by": said_by})
    prop = {
        "path": f"{ROOT}{cr.slug(two[0])}--{cr.slug(two[1])}.md",
        "data": cr.death_text(rec, APART),
        "cites": [],
        "claim": f"{two[0]} and {two[1]} are two people, as {said_by} said",
    }
    got, said = quiet(kernel.bite, box, "two people", ts)  # never a name
    if got == kernel.REFUSED:
        return cr.refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    if why := cr.offered(box, [prop]):
        return cr.refuse(f"the kernel's door: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return cr.refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("find", "apart") or len(argv[1:]) % 2:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    verb, o = argv[0], dict(zip(argv[1::2], argv[2::2]))
    allowed = {"find": {"--box", "--to"},
               "apart": {"--box", "--names", "--said-by", "--now"}}[verb]  # fmt: skip
    need = {"--box"} | ({"--names", "--said-by"} if verb == "apart" else set())
    if not set(o) <= allowed or not need <= set(o) or len(o) * 2 != len(argv) - 1:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    got = opened(o)
    if isinstance(got, str):
        return cr.refuse(got)
    box, cfg, rows = got
    if verb == "find":
        return find(box, cfg, rows, o.get("--to"))
    said_by = " ".join(o["--said-by"].split())
    if not said_by:
        return cr.refuse("--said-by names who says they are two people")
    return part(box, rows, o["--names"], said_by, o.get("--now") or kernel.now())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
