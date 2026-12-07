"""nicknames.py: the names you call people, as a words list. Python 3.9+.

    python adapters/stdlib/nicknames/nicknames.py --from FOLDER --to FILE [--both]
    python adapters/stdlib/nicknames/nicknames.py --box DIR --to FILE [--both]

Ask "when is Mum's appointment" of files that only ever say "Margaret" and
they hold nothing: a word matches as written. A words list teaches the kernel
that one word is another (see [starter-words](../starter-words/)), and this
writes one from what your own files say:

    # notes/family.txt:3 (2 mentions)
    mum = margaret

Where a family word (mum, mom, dad, gran, nana, grandad, auntie, uncle, sis,
bro, hubby and their kin; not father, mother, brother or sister, which are
often a title as in Father Liam) sits beside a capitalised name in one of these
shapes, the nickname is read as the name:

    Mum (Margaret)       Margaret (Mum)       Margaret, my mum
    Auntie Jean          my mum Margaret      my mum is Margaret

A scene's nickname in quotes beside the name is read too (Rowan "Bird"
Hart, Ines ("Sparky")), where the files write it capitalized at least
as often as lowercase; one of several words is said, not written, since the
words list holds one word a side; and words in a thing's title ("title:
Mummy Mayhem") are no nickname.

A day, a month and a word like "The" is no name. With --both the list also
reads the name as the nickname, so "Margaret" finds what is written "Mum".
Each line is shown above with the file and line of its first mention and how
many there were, so you can see why it is there. A nickname that two names
claim ("mum" for Margaret in one file and Mary in another) is kept with both
and said, since it may be two people or a slip; read it before you use it.

FILE is the kernel's words list: write it where your box's words list lives,
outside the box, readable only by you. It is written once, never over a file
that exists, and checks that the kernel reads it before it is kept. Files are
only read. Nothing here decides who a nickname *is*; it copies what you wrote.

Exit codes, the kernel's: 0 written; 42 no nickname found, nothing written;
2 refused (a bad command line, an existing FILE).
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

STDLIB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STDLIB.parents[1]))
import kernel  # noqa: E402

KIN = (
    "mum mummy mom mommy mama mam dad daddy papa pop pops gran granny grannie grandma "
    "grandmother nan nana nanna grandpa granddad grandad grandfather auntie aunty aunt uncle sis bro "
    "hubby husband wife"
).split()
K = "(?P<kin>" + "|".join(sorted(KIN, key=len, reverse=True)) + ")"
N = r"(?P<name>[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]{2,})"
POSS = r"(?:[Mm]y|[Oo]ur)"
ANY = "|".join(sorted(KIN, key=len, reverse=True))
KIN_RX = r"(?:[Mm]y |[Oo]ur )?" + K.replace("(?P<kin>", "(?P<kin>(?i:") + ")"
CAP = (
    "(?P<kin>"
    + "|".join(sorted((k.capitalize() for k in KIN), key=len, reverse=True))
    + ")"
)
SHAPES = [
    re.compile(rf"\b{KIN_RX}\s*\(\s*{N}\s*\)"),  # Mum (Margaret)
    re.compile(rf"\b{N}\s*\(\s*{KIN_RX}\s*\)"),  # Margaret (Mum)
    re.compile(rf"\b{N},?\s+{POSS}\s+(?P<kin>(?i:{ANY}))\b"),  # Margaret, my mum
    re.compile(
        rf"\b{POSS}\s+(?P<kin>(?i:{ANY}))\s+(?:is\s+|was\s+)?{N}\b"
    ),  # my mum Margaret
    re.compile(
        rf"\b{CAP}\s+(?:(?:is|was)\s+)?{N}\b"
    ),  # Auntie Jean, Grandad was Albert
]
#: a scene's nickname, in quotes beside the name: Rowan "Bird" Hart,
#: Ines ("Sparky"); kept only where the files write it capitalized at
#: least as often as lowercase, so a quoted "Thanks" after a name is speech
QUOTED = [
    re.compile(rf"\b{N}\s+[\"“](?P<kin>[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’]+)[\"”]"),
    re.compile(rf"\b{N}\s*\(\s*[\"“](?P<kin>[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’]+)[\"”]\s*\)"),
]  # fmt: skip
#: a nickname of several words, in quotes beside a name: Odette "Big Wheel"
#: Marsh. The words list holds one word a side, so it is said, not written.
LONG = [
    re.compile(rf"\b{N}\s+\(?\s*[\"“](?P<kin>[A-ZÀ-ÖØ-Þ][\w'’-]*(?:\s+[\w'’-]+)+)[\"”]"),
]  # fmt: skip
#: a thing's title as a field's value: "title: Mummy Mayhem" names a rally,
#: so "Mummy Mayhem" is no one's mum, and words in a title are no nickname
#: ('title: Boston Stranglers "Notice of Eviction" Run 2002')
TITLE = re.compile(r"^\s*(?i:title|name|event|rally)\s*:\s*(?P<t>.+?)\s*$")
NOT_NAMES = set(
    "the this that these those and but then there their they when what where why how who which with without from into "
    "monday tuesday wednesday thursday friday saturday sunday mon tue tues wed weds thu thur thurs fri sat sun january february march april may june july august "
    "september october november december said says called asked told came went will would could should has have had was "
    "were been are not yes thanks please also again today tomorrow yesterday tonight morning evening night day week "
    "christmas easter birthday dinner lunch breakfast appointment".split()
)


def in_folder(folder: Path) -> list[tuple[str, Path]]:
    """(path, file) for each file under a folder, hidden ones left out."""
    out = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if p.is_file() and not any(part.startswith(".") for part in rel.parts):
            out.append((rel.as_posix(), p))
    return out


def box_files(cfg: dict) -> list[tuple[str, Path]]:
    """(name, file) for every file the box reads, named as the kernel's
    `pile_of_box` names its passages: the pile folder's by their path, then
    each source's by its name, a slash and its path (a list's own files
    only, named from the folder they share)."""
    out = in_folder(Path(cfg["pile"])) if "pile" in cfg else []
    for name, at in sorted(kernel.sources(cfg).items()):
        if not cfg["sources"][name].startswith("@"):
            part = in_folder(at)
        elif fs := [f for f in kernel.listed(at) if f.is_file()]:
            root = Path(os.path.commonpath([str(f.parent) for f in fs]))
            part = sorted(
                (f.relative_to(root).as_posix(), f)
                for f in fs
                if not any(x.startswith(".") for x in f.relative_to(root).parts)
            )
        else:
            part = []
        out += [(f"{name}/{rel}", p) for rel, p in part]
    return out


def lines_of(files: Path | list[tuple[str, Path]]):
    """(file, line number, line) for each line of each readable text file,
    in a folder or in each (name, file) of a box's."""
    if isinstance(files, Path):
        files = in_folder(files)
    for rel, p in files:
        if p.stat().st_size > kernel.MAX_FILE:
            continue
        try:
            raw = p.read_bytes()
            if b"\0" in raw[: kernel.SNIFF]:
                continue
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            yield rel, n, line


def pairs(line: str, shapes: list) -> list[tuple[str, str, str]]:
    """(nickname, name, the words as written) for each shape the line holds,
    a name that is no name or a family word left out."""
    out, seen = [], set()
    for rx in shapes:
        for m in rx.finditer(line):
            nick, name = (
                " ".join(m.group("kin").lower().split()),
                m.group("name").lower(),
            )
            if (
                name in NOT_NAMES
                or name in KIN
                or nick in NOT_NAMES
                or (nick, name) in seen
            ):
                continue
            seen.add((nick, name))
            out.append((nick, name, m.group()))
    return out


def mentions(files: Path | list[tuple[str, Path]]):
    """((nickname, name), file, line) for each place a nickname sits beside a
    name, in a folder or in each (name, file) of a box's."""
    for file, n, line in lines_of(files):
        for nick, name, _ in pairs(line, SHAPES):
            yield (nick, name), file, n


def titled(said: set[str], titles: set[str]) -> bool:
    """Whether the words as written sit in a thing's title."""
    return any(w in t for w in said for t in titles)


def collect(files: Path | list[tuple[str, Path]], long: dict | None = None):
    """{(nickname, name): (file, line, count)}, first mention kept, a pair
    whose words sit in a thing's title ("title: Mummy Mayhem") left out. With long, a
    dict, the nicknames of several words are put in it, {pair: (file, line)}
    of the first."""
    found: dict[tuple[str, str], list] = {}
    words: dict[tuple[str, str], set[str]] = {}
    titles: set[str] = set()
    longs: dict[tuple[str, str], tuple[str, int]] = {}
    long_words: dict[tuple[str, str], set[str]] = {}
    plain: set[tuple[str, str]] = set()
    #: how much more often a word is written capitalized than lowercase
    lean: dict[str, int] = {}
    for file, n, line in lines_of(files):
        t = TITLE.match(line)
        if t:
            titles.add(" ".join(t["t"].lower().split()))
        for w in re.findall(r"\b[^\W\d_][\w'’]*", line):
            lean[w.lower()] = lean.get(w.lower(), 0) + (-1 if w[0].islower() else 1)
        got, inq = pairs(line, SHAPES), pairs(line, QUOTED)
        plain |= {(nick, name) for nick, name, _ in got}
        for nick, name, said in got + inq:
            words.setdefault((nick, name), set()).add(" ".join(said.lower().split()))
            if (nick, name) in found:
                found[(nick, name)][2] += 1
            else:
                found[(nick, name)] = [file, n, 1]
        for nick, name, said in pairs(line, LONG):
            long_words.setdefault((nick, name), set()).add(
                " ".join(said.lower().split())
            )
            longs.setdefault((nick, name), (file, n))
    if long is not None:
        long.update(
            {k: v for k, v in longs.items() if not titled(long_words[k], titles)}
        )
    return {
        k: tuple(v)
        for k, v in found.items()
        if not titled(words[k], titles) and (k in plain or lean[k[0]] >= 0)
    }


def render(found: dict, both: bool) -> tuple[str, list[str]]:
    """(the words list, the nicknames two names claim)."""
    lines = [
        "# written by nicknames.py from what these files say; read it before you use it",
        "",
    ]
    by_nick: dict[str, list[str]] = {}
    for (nick, name), _ in sorted(found.items()):
        by_nick.setdefault(nick, []).append(name)
    for nick, names in sorted(by_nick.items()):
        for name in names:
            file, line, count = found[(nick, name)]
            lines.append(
                f"# {file}:{line} ({count} mention{'s' if count != 1 else ''}) {nick} = {name}"
            )
        lines.append(f"{nick} = {', '.join(names)}")
    if both:
        by_name: dict[str, list[str]] = {}
        for (nick, name), _ in sorted(found.items()):
            by_name.setdefault(name, []).append(nick)
        lines.append("")
        lines.append(
            "# the other way: the name finds what is written with the nickname"
        )
        for name, nicks in sorted(by_name.items()):
            lines.append(f"{name} = {', '.join(nicks)}")
    return "\n".join(lines) + "\n", sorted(
        n for n, names in by_nick.items() if len(names) > 1
    )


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


def main(argv: list[str]) -> int:
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--from", "--box", "--to"):
            opts[a] = next(it, "")
        else:
            args.append(a)
    both = "--both" in args
    args = [a for a in args if a != "--both"]
    if (
        args
        or not opts.get("--to")
        or bool(opts.get("--from")) == bool(opts.get("--box"))
    ):
        print(__doc__.split("\n\n")[1].splitlines()[0], file=sys.stderr)
        return kernel.REFUSED
    if opts.get("--box"):
        box = Path(opts["--box"])
        if not (box / "kernel.json").exists():
            print("refused: not a kernel box; init first", file=sys.stderr)
            return kernel.REFUSED
        files = box_files(kernel.config(box))
    else:
        folder = Path(opts["--from"])
        if not folder.is_dir():
            print(f"refused: {folder} isn't a folder", file=sys.stderr)
            return kernel.REFUSED
        files = in_folder(folder)
    to = Path(opts["--to"])
    long: dict = {}
    found = collect(files, long)
    for (nick, name), (file, line) in sorted(long.items()):
        print(
            f"not written: {nick!r} for {name}, {escaped(file)}:{line}: the words list"
            " holds one word a side",
            file=sys.stderr,
        )
    if not found:
        print("No nickname found beside a name, so no words list was written.")
        return kernel.ESCALATE
    text, claimed = render(found, both)
    listed, why = kernel.parse_words(text)
    if why is not None:
        print(f"refused: the list it made doesn't read: {why}", file=sys.stderr)
        return kernel.REFUSED
    try:
        fd = os.open(to, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError as e:
        print(f"refused: could not write {to}: {type(e).__name__}", file=sys.stderr)
        return kernel.REFUSED
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    for (nick, name), (file, line, count) in sorted(found.items()):
        print(
            f"{nick} = {name}    {escaped(file)}:{line}  ({count} mention{'s' if count != 1 else ''})"
        )
    for nick in claimed:
        print(
            f"note: {nick!r} is claimed by more than one name; it may be two people. Read it.",
            file=sys.stderr,
        )
    print(f"wrote {to}: {len(listed)} nickname{'s' if len(listed) != 1 else ''}")
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
