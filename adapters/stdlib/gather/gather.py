"""gather.py: folders and files you name, copied into your pile. Python 3.9+.

    python adapters/stdlib/gather/gather.py --from PATH [--from PATH ...] --to FOLDER
        [--keep .py,.md] [--skip tests,data,test_*.py] [--keep-superseded]
        [--point] [--json]

    gather: populated, 148 files copied from 3 places, 214 left out
      panes        61 files
      widgets      74 files
      app.py       1 file
    ## left out
      not a kind you keep          170 files
      a name you skip              41 files
      looks like a key             1 file
      superseded by a later file   2 files

A pile is what the kernel reads. This makes one from places you name: each
folder is copied to FOLDER under its own name, each single file straight
into FOLDER. Your places are only read. One line of a stack per source, so
the list of what a project is made of is the top of its stack.

`--keep` is the file endings that go in (every kind when you give none);
`--skip` is names left out, a folder or a file, `*` standing for anything.
Three things never go in whatever you ask: a file that looks like a key
(.key, .pem, .env, a name holding "secret", an SSH key), a file over 1 MB
(the kernel wouldn't read it), and a hidden folder or one of the kinds no
one reads (.git, node_modules, a virtual environment, caches).

A file superseded by a later one stays out too: one whose first lines hold
a line starting "Superseded by NAME", where NAME is the name (or the name
without its ending) of another file this run copies. A box that serves a
note its own successor replaced answers from the old plan. Its successor
goes in; a file named by hand goes in whatever it says; and a NAME this run
doesn't copy keeps the file, since nothing stands in its place.
--keep-superseded copies them all.

Run it again to refresh: a file gone from a folder you named, or superseded
since, goes from its copy too. Only inside the copies it made: FOLDER's other contents are left.

`--point` copies nothing: each place's files, as they would have been
copied, are written as a list (one path a line) under FOLDER, named for the
place (panes.list), and FOLDER's sources.txt holds a NAME=@LIST line for
each, the --from of `kernel.py init`. A box laid with them reads the files
where they are kept (CONST-VI-9), so it follows them as they change; what a
list names is what was there when it ran, so run it again for a new file.
Point where a box can: a box with sources can't be walked as one folder,
so an add-on that walks its pile itself won't run on it.

It writes under --to and nowhere else. Exit codes, the kernel's: 0 copied;
42 a place you named isn't there (the rest is copied), or nothing was
copied; 2 refused.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = (
    "usage: gather.py --from PATH [--from PATH ...] --to FOLDER "
    "[--keep .py,.md] [--skip tests,data] [--keep-superseded] [--point] [--json]"
)
#: the kernel reads no file bigger than this
BIGGEST = 1_000_000
#: folders no one reads, whatever is asked
NEVER = ("node_modules", "venv", "__pycache__", "dist", "build")
#: names that look like a key: never copied anywhere
KEYS = ("*.key", "*.pem", ".env*", "*secret*", "id_rsa*", "id_ed25519*", "*.p12")
#: a file superseded by a later one: left out unless --keep-superseded
LATER = "superseded by a later file"
#: why a file was left out, in the order said
WHY = ("not a kind you keep", "a name you skip", "looks like a key", "over 1 MB", LATER)
#: "Superseded by NAME" at the start of a line, NAME ended by a space or
#: punctuation; looked for in a file's first lines only (HEAD), so a note
#: that mentions another note's being superseded is not itself
SUPERSEDED = re.compile(r"^\W*superseded by:?\s+([^\s,;()\[\]]+)", re.I)
HEAD = 10


def named(name: str, patterns) -> bool:
    """Whether a file or folder name matches one of the patterns."""
    return any(fnmatch.fnmatch(name.lower(), p.lower()) for p in patterns)


def why_not(path: Path, keep: list[str], skip: list[str]) -> str | None:
    """Why a file stays out, or None when it goes in. A key is said first."""
    if named(path.name, KEYS):
        return "looks like a key"
    if named(path.name, skip):
        return "a name you skip"
    if keep and path.suffix.lower() not in keep:
        return "not a kind you keep"
    try:
        if path.stat().st_size > BIGGEST:
            return "over 1 MB"
    except OSError:
        return "a name you skip"
    return None


def files_of(folder: Path, skip: list[str]):
    """(each file under a folder, as a path from it), hidden folders, the
    ones no one reads, the ones skipped and links left out; sorted."""
    for top, dirs, names in os.walk(folder):
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".") and d not in NEVER and not named(d, skip)
        )
        for n in sorted(names):
            p = Path(top) / n
            if not p.is_symlink() and p.is_file():
                yield p, p.relative_to(folder)


def successor(path: Path) -> str | None:
    """The NAME a file's first lines say supersede it, or None."""
    try:
        with path.open("rb") as f:  # no file over 1 MB gets here
            head = [f.readline().decode("utf-8", "replace") for _ in range(HEAD)]
    except OSError:
        return None
    for line in head:
        m = SUPERSEDED.match(line)
        if m:
            return re.sub(r"\W+$", "", m.group(1)) or None
    return None


def superseded(files: list[Path], found: list[Path]) -> set[Path]:
    """The files FOUND in a folder that name another of FILES (everything
    going in) as their successor, by its name or its name without its
    ending. A file named by hand isn't found, so it is never one."""
    by_name: dict[str, set[Path]] = {}
    for p in files:
        by_name.setdefault(p.name, set()).add(p)
        by_name.setdefault(p.stem, set()).add(p)
    late = set()
    for p in found:
        name = successor(p)
        if name and by_name.get(name, set()) - {p}:
            late.add(p)
    return late


def chosen(sources: list[Path], keep: list[str], skip: list[str], every: bool):
    """(each place there with its files that go in, as (file, path from the
    place), files left out by reason, the places not there). EVERY keeps a
    superseded file."""
    places: list[tuple[Path, list[tuple[Path, Path]]]] = []
    out = dict.fromkeys(WHY, 0)
    missing: list[str] = []
    for src in sources:
        if src.is_dir():
            files = []
            for p, rel in files_of(src, skip):
                why = why_not(p, keep, skip)
                if why:
                    out[why] += 1
                else:
                    files.append((p, rel))
            places.append((src, files))
        elif src.is_file():
            why = why_not(src, [], skip)  # a file named by hand is a kind kept
            if why:
                out[why] += 1
            places.append((src, [] if why else [(src, Path(src.name))]))
        else:
            missing.append(str(src))
    if not every:
        found = [p for s, fs in places if s.is_dir() for p, _ in fs]
        late = superseded([p for _, fs in places for p, _ in fs], found)
        places = [
            (s, [(p, r) for p, r in fs if not (s.is_dir() and p in late)])
            for s, fs in places
        ]
        out[LATER] = len(found) - sum(len(fs) for s, fs in places if s.is_dir())
    return places, out, missing


def copy(src: Path, dst: Path) -> None:
    """One file copied, unless the copy already holds the same bytes."""
    if dst.is_file() and dst.read_bytes() == src.read_bytes():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def sweep(root: Path, kept: set[Path]) -> int:
    """Files under a copy that the source no longer gives, removed, and the
    folders that leaves empty; how many files went."""
    gone = 0
    for top, dirs, names in os.walk(root, topdown=False):
        for n in names:
            p = Path(top) / n
            if p not in kept:
                p.unlink()
                gone += 1
        if Path(top) != root and not os.listdir(top):
            os.rmdir(top)
    return gone


#: the --from lines of `kernel.py init`, one NAME=@LIST a line, under --to
SOURCES = "sources.txt"


def point(
    sources: list[Path], to: Path, keep: list[str], skip: list[str], every: bool = False
):
    """gather's four, with nothing copied: each place's files as a list
    under TO, named for the place, and TO's sources.txt holding each as a
    NAME=@LIST line; a list no longer naming anything is removed."""
    took: list[tuple[str, int]] = []
    places, out, missing = chosen(sources, keep, skip, every)
    lines: dict[str, str] = {}
    for src, files in places:
        names = [str(p) for p, _ in files]
        lst = to / (src.name + ".list")
        if names:
            lst.write_text("".join(n + "\n" for n in names))
            lines[src.name] = f"{src.name}=@{lst}"
        elif lst.is_file():
            lst.unlink()
        took.append((src.name, len(names)))
    kept = to / SOURCES
    have = {}  # other gather lines' sources, sharing this --to, are kept
    if kept.is_file():
        for line in kept.read_text().splitlines():
            if "=" in line:
                have[line.split("=", 1)[0]] = line
    for name, _ in took:
        have.pop(name, None)
    have.update(lines)
    kept.write_text("".join(have[n] + "\n" for n in sorted(have)))
    return took, out, missing, 0


def gather(
    sources: list[Path], to: Path, keep: list[str], skip: list[str], every: bool = False
):
    """(files copied by source, files left out by reason, the sources that
    aren't there, files removed as gone). EVERY copies a superseded file."""
    took: list[tuple[str, int]] = []
    places, out, missing = chosen(sources, keep, skip, every)
    gone = 0
    for src, files in places:
        if src.is_dir():
            root = to / src.name
            kept: set[Path] = set()
            for p, rel in files:
                copy(p, root / rel)
                kept.add(root / rel)
            if root.is_dir():
                gone += sweep(root, kept)
            took.append((src.name, len(kept)))
        else:
            for p, _ in files:
                copy(p, to / src.name)
            took.append((src.name, len(files)))
    return took, out, missing, gone


def count(n: int, word: str = "file") -> str:
    return f"{n} {word}{'s' * (n != 1)}"


def report(took, out, missing, gone, verb: str = "copied") -> dict:
    """The report every report add-on prints: state, one line, rows."""
    n = sum(c for _, c in took)
    left = sum(out.values())
    said = f"{count(n)} {verb} from {count(len(took), 'place')}"
    if left:
        said += f", {left} left out"
    if gone:
        said += f", {gone} removed as gone"
    if missing:
        said += f", {count(len(missing), 'place')} not there"
    groups = [
        (None, [(name, count(c)) for name, c in took]),
        ("left out", [(w, count(out[w])) for w in WHY if out[w]]),
        ("not there", [(m, "named, and not a file or folder") for m in missing]),
    ]
    return {
        "addon": "gather",
        "state": "populated",  # every place named is a row, copied from or not
        "said": said,
        "groups": [
            {"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
            for g, rows in groups
            if rows
        ],
    }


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


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(escaped(r["where"])) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {escaped(doc['said'])}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {escaped(g['name'])}")
        out += [
            f"  {escaped(r['where']):<{w}}  {escaped(r['what'])}".rstrip()
            for r in g["rows"]
        ]
    return "\n".join(out)


def listed(text: str) -> list[str]:
    return [x.strip() for x in text.split(",") if x.strip()]


def main(argv: list[str]) -> int:
    froms: list[str] = []
    opts: dict[str, str] = {}
    as_json = pointing = every = False
    it = iter(argv)
    for a in it:
        if a == "--from":
            froms.append(next(it, ""))
        elif a in ("--to", "--keep", "--skip"):
            opts[a] = next(it, "")
        elif a == "--json":
            as_json = True
        elif a == "--keep-superseded":
            every = True
        elif a == "--point":
            pointing = True
        else:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
    if not froms or not all(froms) or not opts.get("--to"):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    to = Path(opts["--to"]).expanduser().resolve()
    sources = [Path(f).expanduser().resolve() for f in froms]
    for s in sources:
        if s == to or s in to.parents or to in s.parents:
            print(
                f"refused: {s} and {to} hold one another; a copy inside its "
                "own source would copy itself",
                file=sys.stderr,
            )
            return kernel.REFUSED
    names = [s.name for s in sources]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        print(
            f"refused: two places are both named {twice[0]}; one would "
            "overwrite the other. Give each its own --to",
            file=sys.stderr,
        )
        return kernel.REFUSED
    keep = [k if k.startswith(".") else "." + k for k in listed(opts.get("--keep", ""))]
    keep = [k.lower() for k in keep]
    to.mkdir(parents=True, exist_ok=True)
    how = point if pointing else gather
    took, out, missing, gone = how(
        sources, to, keep, listed(opts.get("--skip", "")), every
    )
    doc = report(took, out, missing, gone, "pointed at" if pointing else "copied")
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))
    copied = sum(c for _, c in took)
    return kernel.ESCALATE if missing or not copied else kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
