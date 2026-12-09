"""people.py: everyone your files name, and every place each is mentioned.

    python adapters/stdlib/people/people.py --box DIR [WHO] [--things] [--events] [--json]

The roster of the people your folder speaks of, most mentioned first, and,
named, any one of them with every place they're mentioned:

    $ python adapters/stdlib/people/people.py --box DIR
      212  Kati      in 41 files, 2020-11-07 to 2026-10-16
       96  Ferris    in 18 files, 2021-02-12 to 2026-09-30
    2 people, by what the files do with a name

    $ python adapters/stdlib/people/people.py --box DIR ferris
    2021-02-12  hives/2021.txt:4   Ferris came by for the frames.
    ...
    96 mentions of "Ferris" in 18 files

**A name is known by what the files do with it**, not by a list of names:

- it is written capitalized at least as often as lowercase ("Walked" starts
  sentences, but "walked" outnumbers it, so it is no one; a "kati" typed
  quickly in a chat doesn't cost Kati her name);
- and at least once it does a person's thing: it speaks (a chat's
  `[stamp] Kati:`, "Kati said" and the other speech verbs), or it comes,
  goes, calls, rings, visits, meets, asks, tells, thanks, pays, helps or is
  rung, met, told or thanked by name ("rang Kati", "met Priya at the
  market");
- and it isn't a month's or a weekday's name, which also come and go, or
  a value code writes capitalized (None, True, False).

A name credited ("organized by Fat Bastard and Just the Tiph", or proposed,
founded, run, led or started by) is a person too, a name of several words
kept whole and asked whole. Hosted by isn't a credit: a town or a club hosts
as often. A name only credited is no one where the files also write it
before a year or an anniversary, as a club's or an event's ("Secret Society
- 2003").

A name written with a nickname in quotes beside it (Rowan "Bird" Hart,
Odette "Big Wheel" Marsh) is a person, and so is the nickname, capitalized
and held as a credited name is; the two stand as two people.

A person whose death the box's keeper sealed (consent-register's `died`)
is shown `died DATE`, and their drill-down opens with that record; only a
sealed death that still stands counts, and none is guessed from the files.

Every word that passes is a person, and every time the files write it, in
any case, is a mention. What slips past the shapes is still shown, for you
to weigh: a company that "called" will stand in the roster, and the roster
says what it counted, never who matters.

A mention's date is the latest its line says (the kernel's `newest`), else
the nearest date written above it in its file, else the date its file is
named for; the roster's spans skip what no date reaches, and the drill-down
lists undated mentions last. WHO is matched as a word, case aside.

`--json` gives the roster and every drill-down at once, as one report
(adapters/stdlib/ci/README.md, the report contract): a group a person, most
mentioned first, and a row a mention, its place and then its date and line.
A program that wants everyone's places asks once, and the folder is read
once. With WHO, only that person's group.

With `--things`, what the files write as each person's: "Grandma's
quilt", "Dad's 1964 Vespa GS"; "Deb rode her PX200", where the sentence
names no one else; "the trophy that belonged to Al" (or was made, given,
left or owned by or to them). A thing is up to four words, ending where a
stop, a mark, a number or another person does; a relative is a person, not
a thing ("Deb's husband"), and "Dad's got the keys" or "Sam's put it in"
are Dad and Sam doing, not having. With WHO, that person's things, most
written first, each with where.

With `--events`, the events the files name instead of people: a name
before a year or an anniversary ("Amerivespa 2004"), or one ending in an
event's word ("Duluth Blister Run", "Harter Family Reunion"); with
`--things`, what each holds ("the Amerivespa 2004 patch", "the quilt made
for the Harter Family Reunion").

It only reads. Exit codes, the kernel's: 0 people found; 42 none, or WHO is
no one the files name; 2 refused.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

#: a capitalized word, diacritics welcome, as a name is written
CAP = re.compile(r"\b[A-ZÀ-Ö][a-zà-öø-ÿ'’]+\b")
VERBS = ("said|says|asked|asks|replied|replies|wrote|writes|texted|texts|came"
         "|comes|called|calls|rang|rings|visited|visits|met|meets|told|tells"
         "|thanked|thanks|paid|pays|helped|helps|left|arrived|loves|loved")  # fmt: skip
#: and, for consent, what people do with things and each other as a story
#: tells it ("Femia kept one on the ofrenda shelf"): on a roster these also
#: take "Roofing sent" and "the Methodist died", so only consent reads them
MORE_VERBS = ("kept|keeps|gave|gives|bought|buys|brought|brings|sent|sends|sold"
              "|sells|taught|teaches|married|marries|raised|raises|drove|drives"
              "|rode|rides|worked|works|lived|lives|died|dies|signed|signs"
              "|answered|answers|emailed|emails|phoned|phones")  # fmt: skip
#: a word doing a person's thing, before or after the verb
DOES = re.compile(rf"\b(?P<who1>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)\s+(?:{VERBS})\b")
DOES_WIDE = re.compile(
    rf"\b(?P<who1>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)\s+(?:{VERBS}|{MORE_VERBS})\b"
)
#: but not left or visited, which name a place more often than anyone ("left
#: Portland", "visited Quebec"), nor a way come ("came West"), nor a verb a
#: hyphen joins ("so-called")
DONE_TO = re.compile(
    rf"(?<![\w-])(?!left\b|visit|(?:came|comes)\s+(?:North|South|East|West)\b)(?:{VERBS})\s+(?P<who2>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)\b"
)
#: every verb before a name, left and visited too: what consent holds a file
#: for, where a town held is a grant asked and a person missed is a file let
#: out without their say ("We visited Grandma")
DONE_TO_WIDE = re.compile(
    rf"\b(?:{VERBS}|{MORE_VERBS})\s+(?P<who2>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)\b"
)
SPEAKER = re.compile(
    r"^\s*(?:\[[^\]]+\]|\(?\d{1,4}[/:.-]\d[\d/.:,\s-]*(?:[ap]\.?m\.?)?)[\s,–-]*"
    r"(?P<who3>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)(?: [A-ZÀ-Ö][a-zà-öø-ÿ'’]+)?\s*:"
)
#: a title or a court's role, written capitalized before or for a name
#: ("Mr. Smith", "Prisoner's Defence", "the Coroner"): no one by itself, but
#: Justice is a name too, so consent's wide reading keeps them
ROLES = frozenset(
    "mr mrs ms miss dr sir rev defence justice magistrate coroner jury prisoner"
    " counsel court sergeant constable inspector officer detective"
    # and a paper's ranks and honours before a name ("Col. Culp", "Capt. Loch")
    " col capt lieut maj hon prof".split()
)
NEVER = (
    frozenset(
        "january february march april may june july august september october "
        "november december monday tuesday wednesday thursday friday saturday "
        "sunday "
        # the values code writes capitalized, which a line of code may leave or
        # call ("left None"): no one, though they outnumber every name there is
        "none true false".split()
    )
    | ROLES
)


#: "a rally called Scotch", "is called Moab": called names a thing there
NAMING = re.compile(
    r"\b(?:a|an|the|is|was|are|were|be|been|also|so)(?:\s+[\w'’-]+){0,2}\s+$",
    re.IGNORECASE,
)
#: a name as written: capitalized words, a small word between two of them
#: ("Just the Tiph", "Fat Bastard", "Dudley")
SMALL = ("the", "of", "de", "da", "del", "van", "von", "la", "le")
NAME = (
    r"[A-ZÀ-Ö][a-zà-öø-ÿ'’]+"
    rf"(?:\s+(?:(?:{'|'.join(SMALL)})\s+)?[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)*"
)
#: credited by name: "organized by Fat Bastard and Just the Tiph"; never
#: hosted, which a town or a club does as often ("Hosted by Ogden, Utah")
CREDIT = re.compile(
    r"\b(?i:organi[sz]ed|proposed|founded|run|led|started)\s+by\s+"
    rf"(?P<names>{NAME}(?:(?:\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+){NAME})*)"
)
AND = re.compile(r"\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+")
#: a scene's nickname, in quotes beside a name: Rowan "Bird" Hart, Ines
#: ("Sparky"), Odette "Big Wheel" Marsh; the nickname capitalized, as the
#: nicknames add-on reads it, so a quoted "okay" is speech; bare, only with a
#: surname after it, since a paper quotes a title after a name as often
#: (Capitol "Mohawk", the singing society "Sloboda", South Omaha "Sun")
QUOTED = re.compile(
    rf"\b(?P<name>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)\s*(?P<open>\(\s*)?[\"“](?P<nick>{NAME})[\"”]"
    rf"(?(open)|(?=\s+[A-ZÀ-Ö][a-zà-öø-ÿ'’]+))"
)
#: and, for consent, a bare quote with no surname too: Ray "Hoss" came by
QUOTED_WIDE = re.compile(
    rf"\b(?P<name>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)\s*\(?\s*[\"“](?P<nick>{NAME})[\"”]"
)
#: files of code, whose lines call functions, not people: "calls Willow"
CODE = frozenset(
    ".py .pyi .js .jsx .mjs .ts .tsx .astro .vue .svelte .java .kt .scala .go .rs "
    ".c .h .cc .cpp .hpp .cs .rb .php .swift .sh .bash .zsh .ps1 .sql .css .scss".split()
)


#: a word after a or an, and what describes it, is a kind of someone
A_KIND = re.compile(r"\b(?i:an?)\s+(?:(?!named\b|called\b|of\b|the\b)[a-z]+\s+){0,2}$")
#: a paper's "Mrs. Heintz, of Covington visited", "Mr. Walker of Ocean
#: Springs visited": the town after a name's of is where they're from, not who
#: visited ("the son of Tom visited" is Tom)
FROM = re.compile(r"(?:,|\b[A-ZÀ-Ö][\w'’.]*)\s+of\s+(?:[A-ZÀ-Ö][\w'’.]*\s+){0,2}$")


#: a weekday's short form, no more anyone than its full name; a month's
#: isn't here, since Jan is a name
WEEKDAYS = frozenset("mon tue tues wed thu thur thurs fri sat sun".split())
#: a street's last word after its name ("Harbor Street helped"), no one; not
#: Lane, a name as often ("Penny Lane said")
STREETS = frozenset(
    "street st road rd avenue ave boulevard highway drive terrace crescent"
    " square".split()
)
NAMED_BEFORE = re.compile(r"\b[A-ZÀ-Ö][\w'’.-]*\s+$")
#: a body that meets, says or leaves as one ("The Rambler's Club met", "the
#: Army said", "Door Company left"), and God: no one whose say a roster asks
BODIES = frozenset(
    "club union league board army navy company society committee association"
    " lodge corps council god".split()
)


def acts(shape: re.Pattern, line: str, wide: bool = False) -> str | None:
    """The first word the line has doing a person's thing in this shape,
    lowercased, or None. Called after a thing's article names it. WIDE
    takes one after a or an too ("a friend Maria came")."""
    return next(iter(all_acts(shape, line, wide)), None)


def all_acts(shape: re.Pattern, line: str, wide: bool = False) -> list[str]:
    """Every word the line has doing a person's thing in this shape, as
    acts() takes the first: what consent's wide reading holds a file for
    ("Marisol said … Femia kept one")."""
    out = []
    for got in shape.finditer(line):
        if (
            shape in (DONE_TO, DONE_TO_WIDE)
            and got.group().lower().startswith("called")
            and NAMING.search(line[: got.start()])
        ):
            continue
        if shape is DOES and not wide and A_KIND.search(line[: got.start()]):
            continue  # "an old Indian came in": one of a kind, no name
        if shape is DOES and not wide and FROM.search(line[: got.start()]):
            continue  # "Mrs. Heintz, of Covington visited"
        if (
            shape is DOES
            and not wide
            and got["who1"].lower() in STREETS
            and NAMED_BEFORE.search(line[: got.start()])
        ):
            continue  # "Everyone on Harbor Street helped bail"
        # a name's possessive is the name ("says Gerry's Men's Shed")
        out.append(re.sub(r"['’]s$", "", next(filter(None, got.groups())).lower()))
    return out


def credited(line: str) -> list[str]:
    """The names the line credits with organizing, proposing, founding,
    running, leading or starting something, lowercased, a name of several
    words kept whole."""
    return [
        " ".join(n.lower().split())
        for got in CREDIT.finditer(line)
        for n in AND.split(got["names"])
    ]


#: a message's sender or addressee as the mail reader writes them: "From:
#: Teo Marinescu <teo@example.org>", a name before an address
HEADER = re.compile(
    r"^\s*(?:From|To|Cc):\s*\"?(?P<name>[A-ZÀ-Ö][a-zà-öø-ÿ'’-]+"
    r"(?:\s+[A-ZÀ-Ö][a-zà-öø-ÿ'’-]+){0,2})\"?\s*<[^>@\s]+@"
)


#: a directory's entry: a surname, then the given name (an initial before or
#: after it, a middle name after), a comma (or a parenthesis where the scan
#: lost it), and where they live after h, bds, res or rms: a number, a street
#: or "do" (ditto). "Fairbrother Charles, butcher, 60 Main, h 12 Prince",
#: "Graham C Augustus, (clerk N Y), h Hillside ave". A line's first few
#: characters may be a scan's margin, never a word of prose
LISTED = re.compile(
    r"^(?:(?:(?=\S*[^A-Za-z\s])\S{1,4}|[a-z])\s+){0,3}?"
    r"(?P<name>[A-ZÀ-Ö][a-zà-öø-ÿ'’]+(?:-[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)?"
    r"(?:\s+[A-Z]\.?)?\s+[A-ZÀ-Ö][a-zà-öø-ÿ'’]+(?:\s+[A-ZÀ-Ö][a-zà-öø-ÿ'’]+)?"
    r"(?:\s+[A-Z]\.?)*)\s*(?:,|(?=\())"
    r"(?=.*\b(?:h|bds|res|rms)\.?\s+(?:\w{0,3}\d|do\b|[A-Z]))"
)


#: what a letter opens with before a name, never part of it
GREETED = frozenset({"dear", "hi", "hello", "attn", "to"})
#: what a directory writes after a name, never part of it ("Gourley Ann Mrs")
STYLED = frozenset({"mrs", "miss", "mr", "jr", "sr", "dr", "rev"})


def listed(line: str) -> list[str]:
    """The person a directory's entry is, as the directory writes them,
    lowercased: "fairbrother charles"."""
    got = LISTED.match(line)
    if not got:
        return []
    name = got["name"].lower().split()
    name = name[1:] if name[0] in GREETED else name
    return [" ".join(name[:-1] if name[-1] in STYLED else name)]


#: the last word of a business's name, which mail is sent from as often as
#: from a person ("Australia Post", "Kellner Electric Supply")
TRADE = frozenset(
    "post energy warehouse office services service mutual market supply"
    " agency alerts newsletter news print libraries library jewellers"
    " dermatology medicine practice clinic hospital theatre theater center"
    " centre college school university bank fund insurance team support store"
    " shop company inc ltd llc club society council group trust".split()
)


def sender(line: str) -> list[str]:
    """The person a mail header names, by their whole name, lowercased: a
    name of two or three words, not ending in a business's word. A name of
    one word is as often a shop's (Bunnings) and is left to the rest."""
    got = HEADER.match(line)
    if not got:
        return []
    whole = got["name"].lower().split()
    return [" ".join(whole)] if len(whole) > 1 and whole[-1] not in TRADE else []


def nicknamed(line: str, wide: bool = False) -> list[str]:
    """The names the line writes with a quoted nickname beside them, and
    each nickname, lowercased, a nickname of several words kept whole; WIDE,
    a bare one with no surname after it too."""
    return [
        " ".join(got[part].lower().split())
        for got in (QUOTED_WIDE if wide else QUOTED).finditer(line)
        for part in ("name", "nick")
    ]


def as_word(name: str) -> re.Pattern:
    """A name matched as a whole word or words, case aside, any spacing or a
    hyphen between ("Drury Lane", "Drury-lane"), its 's or not ("Just the
    Tiph's"), but no other word it starts ("Kati'd")."""
    inner = r"(?:\s+|-)".join(map(re.escape, name.split()))
    return re.compile(rf"(?<![\w'’-]){inner}(?![\w-])(?!['’](?![sS]\b))", re.IGNORECASE)


def written_as_name(pile: list[dict], name: str) -> bool:
    """A name of several words is written capitalized (its small words
    aside) at least as often as all in lowercase."""
    up = low = 0
    for c in pile:
        for got in as_word(name).finditer(c["text"]):
            words = got.group().split()
            up += all(w[0].isupper() or w in SMALL for w in words)
            low += got.group().islower()
    return up > 0 and up >= low


#: what follows a club's or an event's name and never a person's: a year,
#: an anniversary ("Secret Society - 2003", "Pharaohs 30th Anniversary")
YEARS = (
    r"\s*[-–—:]?\s*(?:(?:19|20)\d\d\b(?![-/.]\d)|\d+(?:st|nd|rd|th)\b|\d+\s+years?\b)"
)


def titles(pile: list[dict], names: set[str]) -> set[str]:
    """Of these names, the ones the files write before a year or an
    anniversary, as a club's or an event's."""
    shapes = {w: re.compile(as_word(w).pattern + YEARS, re.IGNORECASE) for w in names}
    return {
        w for w, shape in shapes.items() if any(shape.search(c["text"]) for c in pile)
    }


def persons(pile: list[dict], wide: bool = False) -> set[str]:
    """The words the files treat as people: capitalized at least as often as
    lowercase, at least once doing a person's thing in a file that isn't
    code (called only where it isn't naming a thing), and no month or
    weekday. A name the files credit ("organized by Fat Bastard") may be
    several words, kept whole; credited and doing nothing else, it is no one
    where the files also write it before a year or an anniversary, as a
    club's or an event's ("Secret Society - 2003"). A name written with a
    quoted nickname beside it (Rowan "Bird" Hart) is a person, and so is the
    nickname, held the same way.

    WIDE is for consent, where a word wrongly taken for someone holds a file
    for a grant, and a person missed lets it out without their say: it
    keeps every word a narrower reading would pass over as likely no one
    (after left or visited, after a or an, a bare quote with no surname, a
    weekday's short form, a title or a court's role alone, a body
    that meets or says, a town after a name's of)."""
    cased: dict[str, list[int]] = {}
    acted: set[str] = set()
    credit: set[str] = set()
    entries: set[str] = set()  # a directory's or a mail header's, whole
    for c in pile:
        code = Path(c["path"]).suffix.lower() in CODE
        for line in c["text"].splitlines():
            for m in CAP.finditer(line):
                w = re.sub(r"['’]s$", "", m.group().lower())  # Gerry's is Gerry
                cased.setdefault(w, [0, 0])[0] += 1
            if code:
                continue
            for shape in (
                DOES_WIDE if wide else DOES,
                DONE_TO_WIDE if wide else DONE_TO,
                SPEAKER,
            ):
                if wide:
                    acted.update(all_acts(shape, line, wide))
                elif (w := acts(shape, line)) is not None:
                    acted.add(w)
            credit.update(credited(line))
            credit.update(nicknamed(line, wide))
            entries.update(sender(line))
            entries.update(listed(line))
        for w in re.findall(r"\b[a-zà-öø-ÿ][a-zà-öø-ÿ'’]+\b", c["text"]):
            if w in cased:
                cased[w][1] += 1
    entries = {w for w in entries if not set(w.split()) & (NEVER | kernel.FUNCTION)}
    only_credited = credit - acted - entries
    acted |= credit
    single = {
        w
        for w in acted
        if w not in (NEVER - ROLES if wide else NEVER)
        and (wide or w not in WEEKDAYS | BODIES)  # "the Board met Wed"
        and w not in kernel.FUNCTION
        and w in cased
        and cased[w][0] >= cased[w][1]
    }
    named = single | {w for w in acted if " " in w and written_as_name(pile, w)}
    return (named - titles(pile, named & only_credited)) | entries


def file_lines(pile: list[dict]) -> dict[str, list[tuple[int, str]]]:
    """Each file's lines with their numbers, put back together from its
    passages (the kernel cuts a long run of lines into passages of 500)."""
    out: dict[str, list[tuple[int, str]]] = {}
    for c in pile:
        rows = out.setdefault(c["path"], [])
        rows += [(c["line"] + i, ln) for i, ln in enumerate(c["text"].splitlines())]
    return out


def mentions(pile: list[dict], names: set[str]) -> dict[str, list[dict]]:
    """{person: every line mentioning them, dated by the line, the nearest
    date above it, or the file's name}, in file order."""
    out: dict[str, list[dict]] = {w: [] for w in names}
    several = {w: as_word(w) for w in names if " " in w}
    for path, rows in file_lines(pile).items():
        above, filed = "", kernel.newest(path)
        for n, line in rows:
            said = kernel.newest(line)
            here = set(kernel.words(line)) & names
            here |= {w for w in several if several[w].search(line)}
            for w in here:
                out[w].append({"when": said or above or filed, "path": path,
                               "line": n, "text": line.strip()})  # fmt: skip
            if said:
                above = said
    return out


#: a death sealed in the box, as consent-register's `died` writes it
DEATH = ("Person", "Died", "Said by")


def sealed_props(box: Path) -> list[dict]:
    """Each proposal the box's keeper has sealed, read through the kernel: it
    passed its door, is sealed, and still stands; a record that doesn't
    verify gives none. It only reads."""
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return []
    good, out = kernel.sealed(box, rows), []
    for r in rows:
        subj = r.get("subject", "")
        if (
            r.get("kind") != "proposal"
            or r.get("verdict") != "pass"
            or subj not in good
        ):
            continue
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(prop, dict) or kernel.subject_of(prop) != subj:
            continue
        if kernel.standing(box, rows, subj, good[subj])[2] is not None:
            continue
        out.append(prop)
    return out


def deaths(box: Path) -> dict[str, dict]:
    """Who the box's keeper has sealed as having died: {name as the roster
    keys it: {"day", "said by", "path"}}: a sealed proposal that says
    exactly a death; nothing else counts."""
    out = {}
    for prop in sealed_props(box):
        got = {}
        for line in str(prop.get("data", "")).splitlines():
            k, sep, v = line.partition(": ")
            if sep and k in DEATH and k not in got:
                got[k] = v
        if set(got) == set(DEATH) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", got["Died"]):
            name = " ".join(got["Person"].lower().split())
            out[name] = {
                "day": got["Died"],
                "said by": got["Said by"],
                "path": prop["path"],
            }
    return out


#: a listing of who the stories may be about, as consent-register's `known`
#: writes it, and the place it stands for every file
KNOWN = ("Person", "Also", "In", "Said by")
EVERYWHERE = "the whole box"


def listings(box: Path) -> list[dict]:
    """The keeper's sealed listings: {"Person", "Also", "In"} each, a sealed
    proposal that says exactly a listing; nothing else counts."""
    out = []
    for prop in sealed_props(box):
        got = {}
        for line in str(prop.get("data", "")).splitlines():
            k, sep, v = line.partition(": ")
            if sep and k not in got:
                got[k] = v
        if set(KNOWN) <= set(got) <= {*KNOWN, "Born", "Died", "Salt"}:
            out.append({k: got[k] for k in ("Person", "Also", "In")})
    return out


def stands_over(k: dict, path: str) -> bool:
    """A listing stands over a file: the whole box's, or its file or folder."""
    where = k["In"].rstrip("/")
    return k["In"] == EVERYWHERE or path == where or path.startswith(where + "/")


def claimed(ks: list[dict], path: str) -> dict[str, str]:
    """{a name, lowercased: the person the listings standing over PATH say
    it is}: the narrowest listing's word wins a name two share ("Marisol" is
    Marisol Archuleta in the minutes, Marisol Vega everywhere else)."""
    here = [k for k in ks if stands_over(k, path)]
    here.sort(key=lambda k: (k["In"] != EVERYWHERE, len(k["In"])))
    out: dict[str, str] = {}
    for k in here:
        also = [] if k["Also"] == "none" else k["Also"].split("; ")
        for n in (k["Person"], *also):
            out[" ".join(n.lower().split())] = k["Person"]
    return out


def as_listed(found: dict[str, list[dict]], ks: list[dict]) -> dict[str, list[dict]]:
    """FOUND with each mention put under the person a listing standing over
    its file says the name is, by their listed name; the rest as found."""
    out: dict[str, dict[tuple, dict]] = {}
    for w, ms in found.items():
        for m in ms:
            whose = claimed(ks, m["path"]).get(w)
            key = " ".join(whose.lower().split()) if whose else w
            out.setdefault(key, {})[(m["path"], m["line"])] = m  # a line once
    return {w: [got[at] for at in sorted(got)] for w, got in out.items()}


def mark(d: dict | None) -> str:
    return f", died {d['day']}" if d else ""


def shown(w: str) -> str:
    """A name as the roster writes it: each word capitalized, a small word
    inside a name left small ("Just the Tiph")."""
    return " ".join(
        x if i and x in SMALL else x.capitalize() for i, x in enumerate(w.split())
    )


def day(d: str) -> str:
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else "undated"


def roster(found: dict[str, list[dict]], gone: dict | None = None) -> list[str]:
    gone = gone or {}
    rows = sorted(found.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    width = max(len(w) for w, _ in rows)
    out = []
    for w, ms in rows:
        files = len({m["path"] for m in ms})
        dated = sorted(m["when"] for m in ms if m["when"])
        span = f", {day(dated[0])} to {day(dated[-1])}" if dated else ""
        out.append(f"{len(ms):>5}  {shown(w):<{width}}  in {files}"
                   f" file{'s' if files != 1 else ''}{span}{mark(gone.get(w))}")  # fmt: skip
    out.append(f"{len(rows)} people, by what the files do with a name")
    return out


def drill(who: str, ms: list[dict], died: dict | None = None) -> list[str]:
    ms = sorted(ms, key=lambda m: (m["when"] == "", m["when"], m["path"], m["line"]))
    wp = max(len(f"{m['path']}:{m['line']}") for m in ms)
    out = []
    if died:  # the sealed record first: what the keeper said, and who told them
        out.append(
            f"{died['day']:<10}  {died['path']:<{wp}}  died, as {died['said by']} said"
        )
    for m in ms:
        where = f"{m['path']}:{m['line']}"
        out.append(f"{day(m['when']):<10}  {where:<{wp}}  {m['text'][:100]}")
    files = len({m["path"] for m in ms})
    out.append(f'{len(ms)} mention{"s" if len(ms) != 1 else ""} of'
               f' "{shown(who)}" in {files} file{"s" if files != 1 else ""}')  # fmt: skip
    return out


def report(found: dict[str, list[dict]], gone: dict | None = None) -> dict:
    """The roster and every drill-down as one report (ci/README.md, the
    report contract): a group a person, most mentioned first, and a row a
    mention, in the drill-down's order, its place and then its date and
    line. One read of the folder gives all of it."""
    gone, groups = gone or {}, []
    for w, ms in sorted(found.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        ms = sorted(
            ms, key=lambda m: (m["when"] == "", m["when"], m["path"], m["line"])
        )
        died = gone.get(w)
        first = ([{"where": died["path"],
                   "what": f"{died['day']}  died, as {died['said by']} said"}]
                 if died else [])  # fmt: skip
        groups.append({"name": shown(w),
                       "rows": first + [{"where": f"{m['path']}:{m['line']}",
                                         "what": f"{day(m['when'])}  {m['text'][:100]}"}
                                        for m in ms]})  # fmt: skip
    said = f"{len(groups)} people, by what the files do with a name"
    return {"addon": "people", "state": "populated", "said": said, "groups": groups}


#: a word a thing's name never starts or goes on with: "Deb's got it",
#: "Deb's in Gambier", "Grandma's quilt is in the attic"
STOPS = frozenset(
    "a an the and or but nor is was were are be been being has had have will"
    " would can could should may might must do did does to in at on for with"
    " from by of off into onto that which who whom whose when where why how as"
    " if it its not no never always still now then so just very too also got"
    " gets gone going went come came coming sat sits sitting hangs hung lives"
    " lived broke stayed stays here there up down out back over again away"
    " gonna wanna like s my your our this these those than do does did done"
    " what say says gave give once"
    " doing making having getting taking put puts".split()
)
#: who a person's word names is a person, not a thing: "Deb's husband"
KIN = frozenset(
    "mother mom mum mama mam ma father dad papa pa husband wife son daughter"
    " brother sister aunt auntie uncle cousin niece nephew grandma grandpa"
    " granny gran nana grandmother grandfather grandson granddaughter friend"
    " friends boyfriend girlfriend partner fiance fiancee kid kids child"
    " children baby family parents folks wife's in-laws mother-in-law"
    " father-in-law stepmother stepfather stepson stepdaughter"
    # and a household's or a court's people: "his master", "her landlord"
    " master mistress servant landlord landlady employer employee lodger"
    " apprentice counsel prosecutor men women people".split()
)
#: what a one-word, capitalized thing after 's is, as you sealed it ("Word:
#: Helen", "Is: person"), things-ask's suggestion or your own
SETTLED = ("Word", "Is")
#: said of a thing your files can't settle: "Mom's Weiler" (a piano), "Pat's
#: Helen" (a person) are written alike
WEIGH = "a name after 's: you weigh it"


def settled(box: Path) -> dict[str, str]:
    """{word, lowercased: "person" or "thing"}, as you sealed it."""
    out: dict[str, str] = {}
    for prop in sealed_props(box):
        got = {}
        for line in str(prop.get("data", "")).splitlines():
            k, sep, v = line.partition(": ")
            if sep and k in SETTLED and k not in got:
                got[k] = v.strip()
        if set(got) == set(SETTLED) and got["Is"] in ("person", "thing"):
            out[got["Word"].lower()] = got["Is"]
    return out


#: a thing's name as written: up to four words, a stop or a mark ends it
THING = r"(?P<t>[\w][\w'’.-]*(?:\s+[\w][\w'’.-]*){0,3})"
#: what makes a thing a person's, after them: "Deb's PX200", "Dad’s Vespa"
OWNS = r"['’]s\s+" + THING
#: said of a thing, before the person: "the trophy that belonged to Al"
HELD = (
    r"\b(?:the|a|an|this|that|his|her|their)\s+" + THING + r"\s+(?:that\s+|which\s+)?"
    r"(?:was\s+|were\s+|is\s+)?(?:belonged|belongs|belonging|made|built|painted"
    r"|knitted|sewn|carved|given|left|willed|handed\s+down|owned|ridden)\s+(?:to|by)\s+"
)


#: a thing's name ends before one of these: "garage since 2021", "apartment
#: She made", "diabetes every six months"; not yet "home" or "round" ("Deb's Vespa
#: home in the rain" lists "Vespa home"): see the card's misses
ENDS = frozenset(
    "he she i we they you me him them us her his their since until till every"
    " each inside outside before after during about around through per re"
    " instead own towards toward together".split()
)
#: what follows a verb, never a thing: "Sam's put it in the calendar"
VERBED = frozenset("it them him me us you the a an up off".split())
#: a word that, alone, is no thing: "on her mind", "in his own world"
ALONE = frozenset(
    "own mind world life time way turn best part side name word words week"
    " day year month age eyes head hand hands face heart voice self fault"
    " place favourite favorite usual idea call"
    # what a person is or does, not what they have: "his possession", "her
    # person", "my opinion"; and their left or right
    " possession person presence evidence opinion innocence reputation"
    " appearance arrest request manner views feelings confinement allegiance"
    " credit sorrow trial verdict oath wages behalf account sake consent"
    " knowledge leave liberty left right business property".split()
)
#: a body's part is no thing a person keeps: "his left arm", "her face"
BODY = frozenset(
    "arm arms leg legs hand hands foot feet head face eye eyes neck breast"
    " belly stomach back forehead finger fingers shoulder shoulders chest knee"
    " knees loins mouth nose ear ears hair throat body side lip lips teeth".split()
)


def thing(text: str, names: frozenset[str] | set[str] = frozenset()) -> str | None:
    """The thing a phrase names, up to four words, its stops off the end;
    None where it names none, or a person ("husband", "Helen"): "1964 Vespa
    GS", "old blue jacket", "own computer" (but not "own" alone)."""
    words: list[str] = []
    split = text.split()
    for x in split[:4]:
        if x[:1] in "([{":
            break  # "graduation (slow, personal)"
        bare = x.strip(".,;:!?()[]\"'’")
        low = bare.lower()
        if words and (
            low in ENDS
            or low in names
            or low in NEVER  # "meeting Miss Dudley"
            or re.fullmatch(r"\d+(?:[sdl]|st|nd|rd|th)?\.?", low)  # "person 17s"
            or not re.search(r"[^\W\d_]", bare)  # "page 40", "sugars 7.9"
            or (len(low) >= 5 and low.endswith("ed"))  # "stone needed"
            or (len(low) >= 7 and low.endswith("ly"))  # "house completely", not "rally"
        ):
            break
        if bare.endswith("-"):
            break  # "store-", a word the line's end cut in two
        if low in STOPS or not re.fullmatch(r"[\w][\w'’.-]*", bare):
            break  # "the", "UNTIL=2026"
        words.append(bare)
        if low in BODY:
            break  # "left hand pulling" is a hand
        if bare != x.rstrip(".,;:!?)]\"'’") or x[-1:] in ".,;:!?)]":
            break  # "PX200," ends it
    while words and words[-1].lower() in ENDS:
        words.pop()
    kin = {w.lower().removesuffix("'s").removesuffix("’s") for w in words}
    if not words or kin & KIN:  # "Deb's husband", "her mother's"
        return None
    if words[-1].lower() in BODY or len(words[-1]) < 2:  # "left arm", "c"
        return None
    if len(words) == 1 and words[0].lower() in NEVER:  # "Smith's Defence"
        return None
    one = words[0].lower()
    after = split[1].lower() if len(split) > 1 and len(words) == 1 else ""
    if after in VERBED or after[:1].isdigit():
        return None  # "Sam's put it in", "Sam's expires 2029": a verb's
    if len(words) == 1 and (
        one in ALONE
        or one in names
        or one.endswith("ing")  # "Deb's riding": Deb is
        or (len(one) >= 5 and one.endswith("ed"))  # "her engaged"
        or not re.search(r"[^\W\d_]", one.rstrip("stndrh"))  # "her 19", "27th"
    ):
        return None
    return " ".join(words)


def theirs(
    who: str, ms: list[dict], names: set[str], said: dict[str, str] | None = None
) -> list[dict]:
    """Each thing the files write as the person's, a row a line: "Grandma's
    quilt"; "Deb rode her PX200", where the sentence names no one else;
    "the trophy that belonged to Al". In file order, a thing once a line.
    One capitalized word after the 's ("Mom's Weiler", "Pat's Helen") is
    marked `weigh`, unless you sealed what it is (`said`): a person, and it
    is no thing; a thing, and it is one."""
    said = said or {}
    me = as_word(who).pattern
    inner = r"\s+".join(map(re.escape, who.split()))
    mine = rf"(?<![\w'’-]){inner}"  # "Grandma" before its "'s"
    others = [as_word(w) for w in names if w != who]
    out = []
    for m in ms:
        if Path(m["path"]).suffix.lower() in CODE:
            continue  # a path in code: "Notes/Bernie's Vault/"
        got: list[str] = []
        text = m["text"]
        owned = set()  # what follows the 's
        for hit in re.finditer(rf"(?i){mine}{OWNS}", text):
            if re.search(r"(?i)\b(?:st|saint)\.?\s+$", text[: hit.start()]):
                continue  # "St. James's Park": a saint's, a place's name
            got.append(hit["t"])
            owned.add(len(got) - 1)
        for hit in re.finditer(rf"(?i){HELD}{me}", text):
            got.append(hit["t"])
        for sentence in re.split(r"(?<=[.!?;])\s+", text):
            at = re.search(rf"(?i){me}", sentence)
            if not at or any(o.search(sentence) for o in others):
                continue
            after = sentence[at.end() :]  # each her: "her PX200 and her jacket"
            for hit in re.finditer(r"(?i)\b(?:her|his|their)\s+", after):
                got.append(after[hit.end() :])
        seen = set()
        for i, raw in enumerate(got):
            t = thing(raw, names)
            if not t or t.lower() in seen:
                continue
            row = {**m, "thing": t}
            if i in owned and " " not in t and t[:1].isupper():
                if said.get(t.lower()) == "person":
                    continue  # "Pat's Helen", sealed a person
                if said.get(t.lower()) != "thing":
                    row["weigh"] = WEIGH
            seen.add(t.lower())
            out.append(row)
    return out


def things(who: str, rows: list[dict]) -> list[str]:
    """A person's things, most written first, each with where it is."""
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["thing"].lower(), []).append(r)
    width = max(len(rs[0]["thing"]) for rs in by.values())
    out = []
    for k, rs in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        cites = ", ".join(f"{r['path']}:{r['line']}" for r in rs[:3])
        more = f" and {len(rs) - 3} more" if len(rs) > 3 else ""
        weigh = f"  ({WEIGH})" if any("weigh" in r for r in rs) else ""
        out.append(f"{len(rs):>5}  {rs[0]['thing']:<{width}}  {cites}{more}{weigh}")
    n = len(by)
    out.append(f"{n} thing{'s' if n != 1 else ''} your files write as {shown(who)}'s")
    return out


def show_things(
    found: dict,
    names: set[str],
    args: list[str],
    as_json: bool,
    said: dict,
    known: set[str] | None = None,
) -> int:
    """--things: one person's things, or everyone's who has any; with
    `known` (--events), each event's, nothing known its thing."""
    noun, nobody_s = (
        ("events", "any event's") if known is not None else ("people", "anyone's")
    )
    if args:
        who = " ".join(args[0].lower().split())
        if who not in found:
            said = f'No {"event" if known is not None else "one"} your files name answers to "{args[0]}".'
            print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
            return kernel.ESCALATE
        found = {who: found[who]}
    held = {
        w: rs
        for w in found
        if (rs := ([r for r in named_things(found[w], [event_pattern(w)], known - {w},
                                             name=EVENT_NAME, at=AT_EVENT)
                    if r["thing"].split()[-1].lower() not in EVENT_WORDS | WHAT_IT_IS]
                   if known is not None else theirs(w, found[w], names, said)))
    }  # fmt: skip
    if not held:
        said = "No thing your files write as " + (
            f"{shown(next(iter(found)))}'s." if args else nobody_s + "."
        )
        print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    order = sorted(held, key=lambda w: (-len({r["thing"].lower() for r in held[w]}), w))
    if as_json:
        groups = [{"name": shown(w),
                   "rows": [{"where": f"{r['path']}:{r['line']}",
                             "what": f"{r['thing']}  " + (f"({r['weigh']})  " if "weigh" in r else "")
                                     + r["text"][:100]} for r in held[w]]}
                  for w in order]  # fmt: skip
        said = f"{len(groups)} {noun} with things your files write as theirs"
        print(json.dumps({"addon": "people", "state": "populated", "said": said,
                          "groups": groups}, ensure_ascii=False))  # fmt: skip
        return kernel.ALIVE
    if args:
        for line in things(order[0], held[order[0]]):
            print(line)
        return kernel.ALIVE
    width = max(len(shown(w)) for w in order)
    for w in order:
        kinds: dict[str, str] = {}
        for r in held[w]:
            kinds.setdefault(
                r["thing"].lower(), r["thing"] + (" (?)" if "weigh" in r else "")
            )
        print(f"  {shown(w):<{width}}  {', '.join(kinds.values())}")
    print(f"{len(order)} {noun} with things your files write as theirs")
    if any("weigh" in r for rs in held.values() for r in rs):
        print(f"(?): {WEIGH}; things-ask can suggest which, for your seal")
    return kernel.ALIVE


#: what comes before a thing a name holds or gives: "the Gambier patch"
OWNER = r"(?i:the|a|an|our|this|that|my|his|her|their)"
#: what puts a thing in a place or at an event, after it: "the Liberty Bell in Philadelphia"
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
#: a word that, capitalized, is someone, not a landmark or a prize: "Everyone in Paris"
SOMEONE = frozenset(
    "everyone everybody someone somebody anyone anybody nobody people"
    " friends members riders we they i you he she it".split()
)


def named_things(
    ms: list[dict],
    pats: list[re.Pattern],
    known,
    name: str = NAME,
    fold=lambda s: s,
    kinds: frozenset[str] = frozenset(),
    at: str = IN,
) -> list[dict]:
    """Each thing the files write as a place's or an event's, a row a line:
    its own name before or after it ("the Eiffel Tower in Paris", "Big Ben
    in London", "Seattle's Space Needle"), or a thing it gives its name to
    ("the Gambier patch", "the Amerivespa 2004 patch"), or one from or at
    it ("the trophy from Gambier"). `pats` are the name's ways of being
    written, `name` what a name is, `fold` the text's reading (accents
    aside, for a place); nothing `known` (a place, a person) and no one is
    a thing."""
    out = []
    for m in ms:
        text, got = fold(m["text"]), []
        for pat in pats:
            for hit in pat.finditer(text):
                before, after = text[: hit.start()], text[hit.end() :]
                if own := re.match(r"['’]s?\s+", after):  # Seattle's Space Needle
                    rest = after[own.end() :]
                    got_name = re.match(name, rest)
                    got.append(got_name.group() if got_name else thing(rest) or "")
                if (
                    re.search(rf"\b{OWNER}\s+$", before)
                    and not own
                    and after[:1].isspace()
                ):
                    got.append(thing(after.lstrip()) or "")  # the Gambier patch
                lead_in = re.search(r"(?i)\b(?:at|during)\s+(?:the\s+)?$", before)
                if lead_in and at != IN and re.match(r"\s*,\s*", after):
                    rest = re.sub(rf"^\s*,\s*(?:{OWNER}\s+)?", "", after)
                    got.append(thing(rest) or "")  # "At the Reunion, the pie"
                if put := re.search(rf"(?:(?<=\s)|^){at}\s+(?:the\s+)?$", before):
                    lead = before[: put.start()]
                    named = re.search(rf"(?P<n>{name})\s*$", lead)
                    if named and put.group().split()[0].lower() in ("in", "at"):
                        n = re.split(r"(?i)(?:^|\s)(?:the|a|an)\s", named["n"])[-1]
                        opens = lead[: named.end("n") - len(n)].rstrip()
                        if " " in n or not re.search(r"(?:^|[.!?:;\"“”])$", opens):
                            got.append(n)  # Big Ben in London; "Saw the Statue …"
                        # one word opening its sentence is capitalized by
                        # being first: "Born in Michigan", "While in New York"
                    elif lead_thing := re.search(
                        rf"\b{OWNER}\s+(?P<t>(?:[\w'’.-]+\s+){{0,3}}?[\w'’.-]+)\s*$",
                        lead,
                    ):
                        got.append(thing(lead_thing["t"]) or "")  # the trophy from
        seen = set()
        for t in got:
            words = t.strip(" .,;:!?").split()
            cut = next(  # "Held in …" too, but not "Blister Run"
                (i for i, x in enumerate(words)
                 if x.lower() in WAS and (x.islower() or not i)),
                len(words),
            )  # fmt: skip
            t = " ".join(words[:cut])  # "scooter rally held" is the rally
            k = fold(" ".join(t.lower().split()))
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
                or k in kinds
                or k.split()[0] in STOPS
                or re.fullmatch(r"[ivxlc]+", k)  # "Scooter Rage XX": its name
            ):
                continue
            seen.add(k)
            out.append({**m, "thing": t})
    return out


#: what puts a thing at an event: as at a place, and what it was for ("the
#: quilt made for the Harter Family Reunion") or during
AT_EVENT = r"(?i:in|at|from|near|outside|for|during)"
#: an event's name may hold a d' or an l': "Concours d'Elegance"
EVENT_NAME = rf"{NAME}(?:\s+[dl]['’]{NAME})*"
#: a name's last word that says it is an event: "Duluth Blister Run",
#: "Seward Family Reunion", "Saint Patrick's Day Parade"
EVENT_WORDS = frozenset(
    "rally rallye run ride raid fest festival weekend parade reunion picnic"
    " party show jam meet meetup gathering classic camp fair convention expo"
    " tour race races cup derby wedding funeral reception banquet dance ball"
    " homecoming jamboree carnival day night".split()
)
#: what goes before a year and is no event: "In 2004", "Spring 1987", "Aug
#: 2026"
SEASONS = frozenset(
    "spring summer fall autumn winter jan feb mar apr jun jul aug sep sept oct"
    " nov dec mon tue tues wed thu thur thurs fri sat sun".split()
)
#: what an event is, not what it holds: "the Big Wet One scooter rally"
WHAT_IT_IS = frozenset(
    "event events gathering group club photos gallery page theme history season".split()
)


#: after a number, a street: the number is a house's ("Address 2071 SW Park
#: Avenue"), not a year's
HOUSE = re.compile(
    r"\s+(?:(?:[NSEW]\.?\s?){1,2}(?=[A-Z])"  # "2071 SW Park", "2071 S. W. Park"
    r"|(?:[A-Z][\w.]*\s+){1,2}?(?i:ave|avenue|street|road|rd|blvd|boulevard|lane"
    r"|ln|drive|place|pl|way|court|ct|(?:st|dr)\b(?!\.?\s+(?-i:[A-Z][a-z])))\b)"
)


def events(pile: list[dict], people_: set[str]) -> set[str]:
    """The names the files write as events: a name before a year or an
    anniversary ("Amerivespa 2004", "Pharaohs 30th Anniversary"), or one of
    two words or more ending in an event's word ("Duluth Blister Run").
    Never a person, a month, a season, or a word that only starts a
    sentence ("In 2004", "Back in 2004")."""
    out: set[str] = set()
    alone: dict[str, int] = {}  # a single word before a year, how often
    for c in pile:
        if Path(c["path"]).suffix.lower() in CODE:
            continue
        for line in c["text"].splitlines():
            shape = rf"(?P<n>{EVENT_NAME})(?P<y>{YEARS})?(?P<a>\s+Anniversary\b)?"
            for hit in re.finditer(shape, line):
                words = hit["n"].split()
                while words and (words[0].lower() in STOPS
                                 or words[0].lower() in SEASONS
                                 or words[0].lower() in NEVER
                                 or words[0].lower() in SOMEONE):  # fmt: skip
                    words = words[1:]
                if words:  # "Vespa's" is Vespa
                    words[-1] = re.sub(r"['’]s?$", "", words[-1])
                if not words or words[-1].lower() in SMALL:
                    continue
                k = " ".join(words).lower()
                year = (hit["y"] or "").strip(" -–—:")
                ordinal = bool(re.fullmatch(r"\d+(?:st|nd|rd|th)", year))
                if ordinal and hit["a"]:  # "Pharaohs 30th Anniversary": the event
                    k = f"{k} {year.lower()} anniversary"  # not the Pharaohs, a club
                said_year = bool(year) and bool(hit["a"] or not ordinal)
                said_year = said_year and not re.search(r"\byears?$", year)  # how long
                said_year = said_year and not HOUSE.match(line, hit.end())
                said_year = said_year and words[-1].lower() not in NEVER
                ends_event = len(words) > 1 and words[-1].lower() in EVENT_WORDS
                if k in people_ or not (said_year or ends_event):
                    continue
                if " " in k:
                    out.add(k)
                elif k not in EVENT_WORDS:  # "Rally 2004" names none
                    alone[k] = alone.get(k, 0) + 1
    return out | {k for k, n in alone.items() if n >= 2}  # "Amerivespa 2004", twice


def event_pattern(w: str) -> re.Pattern:
    """An event's name, its year or anniversary after it or not, as one."""
    return re.compile(as_word(w).pattern + rf"(?:{YEARS})?", re.IGNORECASE)


def show_events(
    pile, people_: set[str], args: list[str], as_json: bool, owned: bool
) -> int:
    """--events: the events the files name, as the roster is, or, with WHO,
    every line naming one; with --things, what each holds."""
    names = events(pile, people_)
    if not names:
        said = "No name in your folder is written the way an event is."
        print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    found = {w: ms for w, ms in mentions(pile, names).items() if ms}
    if not found:
        said = "No name in your folder is written the way an event is."
        print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    names = set(found)
    if owned:
        return show_things(found, names, args, as_json, {}, known=names | people_)
    said_ = "events, by what the files do with a name"
    if args:
        who = " ".join(args[0].lower().split())
        if who not in found:
            said = f'No event your files name answers to "{args[0]}".'
            print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
            return kernel.ESCALATE
        found = {who: found[who]}
        if not as_json:
            for line in drill(who, found[who]):
                print(line)
            return kernel.ALIVE
    if as_json:
        r = report(found)
        r["said"] = r["said"].replace("people, by what the files do with a name", said_)
        print(json.dumps(r, ensure_ascii=False))
        return kernel.ALIVE
    lines = roster(found)
    lines[-1] = lines[-1].replace("people, by what the files do with a name", said_)
    for line in lines:
        print(line)
    return kernel.ALIVE


def nobody(said: str) -> dict:
    return {"addon": "people", "state": "empty", "said": said, "groups": []}


def main(argv: list[str]) -> int:
    as_json, owned, held = "--json" in argv, "--things" in argv, "--events" in argv
    flags = ("--json", "--things", "--events")
    opts, args, it = {}, [], iter(a for a in argv if a not in flags)
    for a in it:
        if a == "--box":
            opts[a] = next(it, "")
        else:
            args.append(a)
    if not opts.get("--box") or len(args) > 1 or any(a.startswith("-") for a in args):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    pile = kernel.pile_of_box(kernel.config(box))
    names = persons(pile)
    if held:  # events need no person
        return show_events(pile, names, args, as_json, owned)
    if not names:
        said = "No word of your folder does what the files do with a name."
        print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
        return kernel.ESCALATE
    ks = listings(box)
    names |= {f for k in ks for f in claimed([k], k["In"])} if ks else set()
    found, gone = mentions(pile, names), deaths(box)
    if ks:
        found = as_listed(found, ks)
    found = {w: ms for w, ms in found.items() if ms}  # a name never mentioned
    if owned:
        return show_things(found, names, args, as_json, settled(box))
    if args:
        who = " ".join(args[0].lower().split())
        if who not in found:
            said = f'No one your files name answers to "{args[0]}".'
            print(json.dumps(nobody(said), ensure_ascii=False) if as_json else said)
            return kernel.ESCALATE
        if as_json:
            print(json.dumps(report({who: found[who]}, gone), ensure_ascii=False))
            return kernel.ALIVE
        for line in drill(who, found[who], gone.get(who)):
            print(line)
        return kernel.ALIVE
    if as_json:
        print(json.dumps(report(found, gone), ensure_ascii=False))
        return kernel.ALIVE
    for line in roster(found, gone):
        print(line)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
