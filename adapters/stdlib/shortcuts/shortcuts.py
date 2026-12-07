r"""shortcuts.py: link files dragged to a desktop or a folder, as their title
and address. Python 3.9+.

    python adapters/stdlib/shortcuts/shortcuts.py mirror --from FOLDER --to MIRROR

Walks FOLDER for the three text or property-list kinds of link file and writes
each as one passage, the title its name gives beside the address it holds:

    Allotment rules.url       ->   Allotment rules
                                   https://example.org/allotment/rules

- `.url`, a Windows Internet Shortcut: the `URL=` of its `[InternetShortcut]`
  section, read as INI. Decoded as UTF-8, else as Windows-1252 (the address is
  ASCII; only other keys, such as an icon's path, may not be).
- `.webloc`, a macOS web location: the `URL` key of its property list, XML or
  binary.
- `.desktop`, a Linux desktop entry: a `Type=Link` gives its `Name`, `Comment`
  and `URL`; a `Type=Application` gives a launcher's `Name`, `GenericName`,
  `Comment`, `Keywords` and the command it runs (`Exec`), since "where's the
  launcher for X" is a fair question. Each value is written as the file holds
  it, one to a line, with no label added. Any other type, or one marked
  `Hidden=true` (deleted, by the spec), is skipped and counted.

A Windows `.lnk` is binary and not read: it is neither written nor counted.

Only what's inside the file and its name is written, never its modified time,
so the same folder gives the same bytes on any copy. Each file is written to
MIRROR at the same relative path with `.txt` added. FOLDER is only read. A
file with no address, or that cannot be read, is skipped and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import configparser
import os
import plistlib
import re
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

#: the escapes a desktop entry's string value may hold
ESCAPE = re.compile(r"\\(.)")
ESCAPES = {"s": " ", "n": " ", "t": " ", "r": " ", "\\": "\\"}
#: what a launcher's passage holds, in this order
LAUNCHER = ("Name", "GenericName", "Comment", "Keywords", "Exec")


def one_line(value: str) -> str:
    return " ".join(value.split())


def ini(text: str) -> configparser.ConfigParser:
    """A parser that keeps keys' case, splits only at "=", and treats a
    [DEFAULT] section as any other (Windows writes one, holding BASEURL)."""
    cp = configparser.ConfigParser(
        interpolation=None,
        strict=False,
        delimiters=("=",),
        default_section="\0",
    )
    cp.optionxform = str
    cp.read_string(text)
    return cp


def decode(data: bytes, cp1252: bool) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        if not cp1252:
            raise
        return data.decode("cp1252")


def lines(*values: str) -> str:
    """The values, one to a line and none empty, with no label of this
    reader's own: a word written into every passage would let a question
    about something the folder doesn't hold be answered by any of them."""
    return "\n".join(v for v in map(one_line, values) if v) + "\n"


def passage(title: str, url: str, comment: str = "") -> str | None:
    return lines(title, comment, url) if one_line(url) else None


def read_url(data: bytes, title: str) -> str | None:
    cp = ini(decode(data, cp1252=True))
    if not cp.has_section("InternetShortcut"):
        return None
    return passage(title, cp.get("InternetShortcut", "URL", fallback=""))


def read_webloc(data: bytes, title: str) -> str | None:
    plist = plistlib.loads(data)
    url = plist.get("URL") if isinstance(plist, dict) else None
    return passage(title, url) if isinstance(url, str) else None


def read_desktop(data: bytes, title: str) -> str | None:
    cp = ini(decode(data, cp1252=False))
    if not cp.has_section("Desktop Entry"):
        return None
    entry = {
        k: ESCAPE.sub(lambda m: ESCAPES.get(m.group(1), m.group(0)), v)
        for k, v in cp.items("Desktop Entry")
    }
    if entry.get("Hidden", "").strip() == "true":
        return None
    name = one_line(entry.get("Name", "")) or title
    kind = entry.get("Type", "").strip()
    if kind == "Link":
        return passage(name, entry.get("URL", ""), entry.get("Comment", ""))
    if kind == "Application":
        entry["Name"] = name
        return lines(*(entry.get(k, "") for k in LAUNCHER))
    return None


READERS = {".url": read_url, ".webloc": read_webloc, ".desktop": read_desktop}


def convert(data: bytes, name: str) -> str | None:
    """The passage for one link file called `name`, or None if it holds none."""
    path = Path(name)
    return READERS[path.suffix.lower()](data, path.stem)


EXTS = tuple(READERS)
ERRORS = (OSError, UnicodeDecodeError, ValueError, ExpatError, configparser.Error)

USAGE = "usage: shortcuts.py mirror --from FOLDER --to MIRROR"


def _goes_out(p: Path, folder: Path) -> bool:
    """Whether `p` is a link to a file outside `folder`: a clone or an unpacked
    archive can hold one to a key or a history. It is named on stderr and left
    unread; a link that stays inside is read as a file is."""
    if not p.is_symlink():
        return False
    if Path(os.path.realpath(p)).is_relative_to(Path(os.path.realpath(folder))):
        return False
    rel = p.relative_to(folder).as_posix()
    print(f"skipped {rel}: a link to a file outside the folder", file=sys.stderr)
    return True


def _sources(folder: Path) -> list[Path]:
    """Files under `folder` this reads, sorted by relative path. Hidden folders
    and files are skipped; symlinked folders are not followed."""
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if not name.startswith(".") and name.lower().endswith(EXTS) and p.is_file():
                found.append(p)
    found.sort(key=lambda p: p.relative_to(folder).as_posix())
    return [p for p in found if not _goes_out(p, folder)]


def _within(inner: Path, outer: Path) -> bool:
    return inner == outer or outer in inner.parents


def wrap(line: str, width: int = kernel.MAX_CHUNK) -> list[str]:
    """`line` broken at spaces into pieces of at most `width` characters; a
    run with no space that long is cut where it reaches it."""
    out = []
    while len(line) > width:
        cut = line.rfind(" ", 1, width + 1)
        if cut <= 0:
            cut = width
        out.append(line[:cut].rstrip())
        line = line[cut:].lstrip(" ")
    return out + [line]


def fit(
    text: str, places: dict[str, str] | None = None, limit: int = kernel.MAX_FILE
) -> list[tuple[str, dict[str, str]]]:
    """`text` as the files the kernel reads whole: each line broken at spaces
    to the kernel's chunk (`wrap`), and the lines cut into parts of at most
    `limit` bytes as UTF-8, where a passage ends (a blank line, or a line the
    map places) in the second half of a part, else between two lines. Each
    part comes with its own map of places, by its own line numbers: a line's
    place goes with its first piece, and a part that opens inside a passage
    says the place that passage is at."""
    found = places or {}
    ends = text.endswith("\n")
    rows = [(w, k, j) for k, ln in enumerate((text[:-1] if ends else text).split("\n"), 1)
            for j, w in enumerate(wrap(ln))]  # fmt: skip
    out: list[list[tuple[str, int, int]]] = []
    piece: list[tuple[str, int, int]] = []
    size = cut = 0
    for row in rows:
        raw = len(row[0].encode("utf-8")) + 1
        if piece and size >= limit // 2 and (not piece[-1][0].strip() or (row[2] == 0 and str(row[1]) in found)):  # fmt: skip
            cut = len(piece)
        if piece and size + raw > limit:
            out.append(piece[: cut or len(piece)])
            piece = piece[cut or len(piece) :]
            size = sum(len(r[0].encode("utf-8")) + 1 for r in piece)
            cut = 0
        piece.append(row)
        size += raw
    out.append(piece)
    done = []
    for i, part in enumerate(out):
        while i and part and not part[0][0].strip():
            part = part[1:]
        while i < len(out) - 1 and part and not part[-1][0].strip():
            part = part[:-1]
        mine = {}
        for n, (line, k, j) in enumerate(part, 1):
            if j == 0 and str(k) in found:
                mine[str(n)] = found[str(k)]
            elif line.strip() and (n == 1 or not part[n - 2][0].strip()):
                before = [int(x) for x in found if int(x) <= k]
                if before:
                    at = max(before)
                    mine[str(n)] = found[str(at)]
                    if mine[str(n)] == f"line {at}":  # a line its own place
                        mine[str(n)] = f"line {k}"
        body = "\n".join(line for line, _, _ in part)
        done.append((body + ("\n" if ends or i < len(out) - 1 else ""), mine))
    return done


def write_parts(
    dst: Path, rel: str, text: str, places: dict[str, str] | None = None
) -> None:
    """Write `text` as `MIRROR/<rel>.txt` and, when the kernel would not read
    it whole, as its parts, `<rel>.part2.txt` and on; with `places`, each
    file's map in `MIRROR/.places/`, as the mirror contract says. Parts an
    earlier, longer run left behind are removed."""
    pieces = fit(text, places)
    for n, (piece, found) in enumerate(pieces, 1):
        name = f"{rel}.txt" if n == 1 else f"{rel}.part{n}.txt"
        (dst / name).parent.mkdir(parents=True, exist_ok=True)
        (dst / name).write_bytes(piece.encode("utf-8", "replace"))
        if places is not None:
            doc = {"source": rel, "places": found}
            (dst / ".places" / (name + ".json")).parent.mkdir(
                parents=True, exist_ok=True
            )
            (dst / ".places" / (name + ".json")).write_bytes(
                (json.dumps(doc, ensure_ascii=False) + "\n").encode("utf-8")
            )
    n = len(pieces) + 1
    while (dst / f"{rel}.part{n}.txt").is_file():
        (dst / f"{rel}.part{n}.txt").unlink()
        (dst / ".places" / f"{rel}.part{n}.txt.json").unlink(missing_ok=True)
        n += 1


# differs on purpose: convert needs the file's name, for its kind
def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = convert(path.read_bytes(), path.name)
            if text is None:
                skipped += 1
                continue
            write_parts(dst, rel.as_posix(), text)
        except ERRORS:
            skipped += 1
            continue
        wrote += 1
    return wrote, skipped


def main(argv: list[str]) -> int:
    opts = dict(zip(argv[1::2], argv[2::2])) if argv[:1] == ["mirror"] else {}
    if len(argv) != 5 or sorted(opts) != ["--from", "--to"]:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if not Path(opts["--from"]).is_dir():
        print(f"refused: not a folder: {opts['--from']}", file=sys.stderr)
        return kernel.REFUSED
    src = Path(opts["--from"]).resolve()
    dst = Path(opts["--to"]).resolve()
    if _within(dst, src) or _within(src, dst):
        print(
            "refused: MIRROR and FOLDER must not be inside one another", file=sys.stderr
        )
        return kernel.REFUSED
    wrote, skipped = mirror(src, dst)
    print(f"wrote {wrote} files to {opts['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
