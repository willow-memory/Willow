"""fuzzy_dates.py: dates that admit doubt, read with their doubt kept, in EDTF.

    python adapters/stdlib/fuzzy-dates/fuzzy_dates.py --box DIR

A family history says "about 1880", a letter "sometime in March", a label
"the 1990s". The kernel's dates are exact days, so these say nothing to it;
this reads them with the doubt kept, in EDTF (ISO 8601-2, the library
world's format for exactly this), each with the phrase as written and where:

    1880~      about 1880             family/gran.md:4
    188X       the early 1880s        family/gran.md:9
    1944-21    spring 1944            letters/war.md:2
    XXXX-03    sometime in March      notes.md:7
    1880/1885  between 1880 and 1885  family/tree.md:3
    ../1900    before 1900            family/tree.md:8

The grammar is words, small and said in full, and nothing else is guessed:

- about, around, circa, c., roughly or approximately, then a month and
  year or a year: `1880~`, `1972-03~` (approximate);
- maybe, possibly or perhaps, then a year: `1880?` (uncertain);
- a decade, the 1880s, with or without early, mid or late: `188X`;
- spring, summer, autumn, fall or winter, then a year: EDTF's seasons,
  `1944-21` to `1944-24`;
- before or after a year: `../1900`, `1950/..`;
- between one year and another, or from one to another: `1880/1885`;
- sometime in a month: `XXXX-03` for a year unsaid, `1972-03` with one;
- early or late in a year, the early or latter part of it, the close, end or
  beginning of it: the year, `1872`, with early or late left in the phrase;
- a year said as two digits, in '79 or of '79, or a season of it, spring of
  '79: `XX79`, `XX79-21`, the century left unspecified because it is unsaid.

- a month and its year with no day, March 1972 or the ISO 1972-03: `1972-03`,
  the day being the doubt;
- a whole day the kernel doesn't read: in words, at any year (3 March 1972,
  the 3rd of March 1972, April 25, 1759, 12 MAR 1871: `1759-04-25`), or in
  numbers in a year outside its 1900-2099 (1759-04-25, 25/04/1759);
- a year with its era, back to the first: AD 950 `0950`, 450 BC `-0449`
  (EDTF counts as astronomers do, 1 BC being 0000), about, before or after
  one too (`-0449~`, `../-1199`).
A year is four digits, 1000 to 2999, or said with its era, so a price or a
page number never reads as one. Early, mid and late stay in the phrase, not
the EDTF: the decade is what the format can carry. A day the kernel reads
(`newest`: 2003-05-01, 21/10/2026) is left to it.

It only reads. Exit codes, the kernel's: 0 fuzzy dates found; 42 none; 2
refused.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october "
    "november december".split()
)}  # fmt: skip
for _m, _i in list(MONTHS.items()):
    MONTHS[_m[:3]] = _i
SEASONS = {"spring": 21, "summer": 22, "autumn": 23, "fall": 23, "winter": 24}
#: an era, in capitals only: "12 ad slots" is no year
AD = r"(?-i:A\.?D\.?|C\.?E\.?)"
BC = r"(?-i:B\.?C\.?(?:E\.?)?)"
#: a year, four digits, 1000 to 2999, and never one before Christ ("about
#: 1000 BC" is the era's to read)
YEAR = rf"(?P<year>[12]\d{{3}})(?!\d)(?!\s*{BC}(?![\w.]))"
MONTH = r"(?P<month>" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b"
APOS = r"['’](?P<yy>\d\d)(?!\d|s\b)"  # '71, with the century unsaid; '60s is a decade
SEASON = r"(?P<season>spring|summer|autumn|fall|winter)"
DAY = r"(?P<day>[1-9]|[12]\d|3[01])"
#: a four-digit year the kernel's 1900-2099 leaves out
ODD = r"(?P<year>(?!19|20)[12]\d{3})(?!\d)"
#: how many days each month can have; February its 29, since a calendar of
#: the time may leap where today's wouldn't (Julian 1700)
LENGTH = {2: 29, 4: 30, 6: 30, 9: 30, 11: 30}
SHAPES = [
    ("about", re.compile(
        rf"\b(?:about|around|circa|c\.|roughly|approximately)\s+(?:{MONTH}\s+)?{YEAR}",
        re.IGNORECASE)),
    ("maybe", re.compile(rf"\b(?:maybe|possibly|perhaps)\s+{YEAR}", re.IGNORECASE)),
    ("decade", re.compile(
        rf"\b(?:(?:early|mid|late)[\s-]+)?(?:the\s+)?(?P<year>[12]\d{{2}}0)s\b(?!\s*{BC})",
        re.IGNORECASE)),
    ("season", re.compile(
        rf"\b(?P<season>spring|summer|autumn|fall|winter)(?:\s+of)?\s+{YEAR}",
        re.IGNORECASE)),
    ("before", re.compile(rf"\bbefore\s+{YEAR}", re.IGNORECASE)),
    ("after", re.compile(rf"\bafter\s+{YEAR}", re.IGNORECASE)),
    ("between", re.compile(
        rf"\b(?:between|from)\s+{YEAR}\s+(?:and|to|until)\s+(?P<year2>[12]\d{{3}})(?!\d)",
        re.IGNORECASE)),
    ("sometime", re.compile(
        rf"\bsometime\s+in\s+{MONTH}(?:\s+{YEAR})?", re.IGNORECASE)),
    ("within", re.compile(
        r"\b(?:(?:early|late)\s+in"
        r"|(?:the\s+)?(?:early|latter|first|last)\s+part\s+of"
        rf"|(?:the\s+)?(?:close|end|beginning)\s+of)\s+(?:the\s+year\s+)?{YEAR}",
        re.IGNORECASE)),
    ("season2", re.compile(rf"\b{SEASON}(?:\s+of)?\s+{APOS}", re.IGNORECASE)),
    ("year2", re.compile(rf"\b(?:in|of)\s+{APOS}", re.IGNORECASE)),
    # a month and its year with no day: the day is the doubt. Never a day's
    # month ("3 March 1972", "3rd of March"), which is a date with its day
    ("month", re.compile(
        rf"(?<!\d )(?<!\d(?:st|nd|rd|th) )(?<!\d(?:st|nd|rd|th) of )"
        rf"\b{MONTH}(?:\s+of)?,?\s+{YEAR}", re.IGNORECASE)),
    # the ISO year and month, 2003-05: never part of a whole day, 2003-05-01
    ("iso-month", re.compile(rf"(?<![\d./-])\b{YEAR}-(?P<mm>0[1-9]|1[0-2])(?![\d-])")),
    # a whole day the kernel doesn't read: in words, at any year ("25th April
    # 1759", "the 3rd of March 1972", "12 MAR 1871", "April 25, 1759"), or in
    # numbers in a year outside its 1900-2099 ("1759-04-25", "25/04/1759")
    ("day", re.compile(
        rf"(?<![\d./-])(?:the\s+)?{DAY}(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}\.?,?\s+{YEAR}",
        re.IGNORECASE)),
    ("month-day", re.compile(
        rf"\b{MONTH}\.?\s+{DAY}(?:st|nd|rd|th)?,?\s+{YEAR}", re.IGNORECASE)),
    ("iso-day", re.compile(
        rf"(?<![\d./-])\b{ODD}-(?P<mm>0[1-9]|1[0-2])-(?P<dd>0[1-9]|[12]\d|3[01])(?![\d-])")),
    ("dmy", re.compile(
        rf"(?<![\d./-])\b(?P<a>\d{{1,2}})(?P<sep>[/.])(?P<b>\d{{1,2}})(?P=sep){ODD}(?![\d./-])")),
    # a year with its era, AD or BC (CE, BCE), any year back to the first:
    # "AD 950", "1066 AD", "450 BC", and about or circa one ("c. 450 BC")
    ("era", re.compile(
        rf"\b(?:(?P<about>about|around|circa|c\.|roughly|approximately)\s+"
        rf"|(?P<rel>before|after)\s+)?"
        rf"(?:(?-i:A\.?D\.?)\s*(?P<ad>\d{{1,4}})(?!\d|[-/.]\d)"  # AD leads; CE never does
        rf"|(?<![\d.,/-])(?P<n>\d{{1,4}})\s*(?P<era>{AD}|{BC})(?!\s+[a-z]))"  # "18 CE hours"
        rf"(?![\w.])", re.IGNORECASE)),
]  # fmt: skip


def day_of(year: str, month: int, day: int) -> str:
    """YYYY-MM-DD, or "" where the month has no such day."""
    return f"{year}-{month:02}-{day:02}" if day <= LENGTH.get(month, 31) else ""


def edtf(kind: str, m: re.Match) -> str:
    """The match's EDTF: the doubt kept, and nothing added; "" for a day
    no month has (31 April, 31/04/1759)."""
    got = m.groupdict()
    if kind in ("day", "month-day"):
        return day_of(got["year"], MONTHS[got["month"].lower()], int(got["day"]))
    if kind == "iso-day":
        return day_of(got["year"], int(got["mm"]), int(got["dd"]))
    if kind == "dmy":  # read only where it can't be misread, as the kernel reads
        a, b = int(got["a"]), int(got["b"])
        if a == b or a > 12 >= b:
            return day_of(got["year"], b, a)
        return day_of(got["year"], a, b) if b > 12 >= a else ""
    if kind == "era":
        n = int(got["ad"] or got["n"])
        bc = bool(got["era"]) and got["era"].upper().startswith("B")
        if n == 0:
            return ""  # no year 0 is said: 1 BC is followed by AD 1
        # EDTF counts as astronomers do: 1 BC is 0000, 450 BC is -0449
        year = f"-{n - 1:04}" if bc and n > 1 else ("0000" if bc else f"{n:04}")
        if got["rel"]:
            return f"../{year}" if got["rel"].lower() == "before" else f"{year}/.."
        return year + ("~" if got["about"] else "")
    year = got.get("year") or ""
    if kind == "about":
        month = got.get("month")
        return f"{year}-{MONTHS[month.lower()]:02}~" if month else f"{year}~"
    if kind == "maybe":
        return f"{year}?"
    if kind == "decade":
        return f"{year[:3]}X"
    if kind == "season":
        return f"{year}-{SEASONS[got['season'].lower()]}"
    if kind == "before":
        return f"../{year}"
    if kind == "after":
        return f"{year}/.."
    if kind == "between":
        return f"{year}/{got['year2']}"
    if kind == "within":
        return year  # the year is what the format carries; early or late stays in the phrase
    if kind == "season2":
        return f"XX{got['yy']}-{SEASONS[got['season'].lower()]}"
    if kind == "year2":
        return f"XX{got['yy']}"  # the century is unsaid, so it is left unspecified
    if kind == "iso-month":
        return f"{year}-{got['mm']}"
    month = f"{MONTHS[got['month'].lower()]:02}"
    return f"{year}-{month}" if year else f"XXXX-{month}"


def found(pile: list[dict]) -> list[tuple[str, str, str, int]]:
    """(EDTF, the phrase as written, path, line) for every fuzzy date, by
    file, line and place in the line; overlapping readings keep the first."""
    out = []
    for c in pile:
        for i, line in enumerate(c["text"].splitlines()):
            hits = []
            for kind, shape in SHAPES:
                for m in shape.finditer(line):
                    if read := edtf(kind, m):
                        hits.append((m.start(), m.end(), read, m.group()))
            kept, used = [], set()
            for start, end, read, phrase in sorted(hits):
                if not used & set(range(start, end)):
                    kept.append((read, " ".join(phrase.split()), c["path"],
                                 c["line"] + i))  # fmt: skip
                    used |= set(range(start, end))
            out += kept
    return out


def escaped(text: str) -> str:
    """Text taken from the person's files, safe to print: each control
    character (C0, DEL, C1) is shown as \\xNN, so a name can't move the cursor,
    set the window title or write the clipboard; the rest is left as it is."""
    out = []
    for c in text:
        n = ord(c)
        if 0xDC80 <= n <= 0xDCFF:  # a byte that isn't UTF-8, kept by the OS
            n -= 0xDC00
        elif not (n < 0x20 or 0x7F <= n < 0xA0):
            out.append(c)
            continue
        out.append(f"\\x{n:02x}")
    return "".join(out)


def show(rows: list[tuple[str, str, str, int]]) -> list[str]:
    we = max(len(r[0]) for r in rows)
    wp = max(len(r[1]) for r in rows)
    out = [
        f"{read:<{we}}  {phrase:<{wp}}  {escaped(path)}:{n}"
        for read, phrase, path, n in rows
    ]
    out.append(f"{len(rows)} fuzzy date{'s' if len(rows) != 1 else ''},"
               " the doubt kept")  # fmt: skip
    return out


def main(argv: list[str]) -> int:
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a == "--box":
            opts[a] = next(it, "")
        else:
            args.append(a)
    if not opts.get("--box") or args:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    rows = found(kernel.pile_of_box(kernel.config(box)))
    if not rows:
        print("No date of your folder admits doubt in words this reads.")
        return kernel.ESCALATE
    for line in show(rows):
        print(line)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
