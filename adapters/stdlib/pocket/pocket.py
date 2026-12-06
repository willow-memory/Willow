r"""pocket.py: Pocket's export as one dated line per saved article. Python 3.9+.

    python adapters/stdlib/pocket/pocket.py mirror --from FOLDER --to MIRROR

Pocket closed in 2025; what is left of it is the export. This reads both of
its shapes, recognised by what they hold, never by their names:

- the older `ril_export.html`: an `<h1>Unread</h1>` and an `<h1>Read
  Archive</h1>`, each over a list of `<a href=... time_added=... tags=...>`;
- the 2025 CSV (`part_000000.csv` and on), whose header is exactly
  `title,url,time_added,tags,status`, tags joined by `|`.

Each article is one line, the day it was saved (UTC) first, then only what
Pocket held: title, address, tags, and the status as Pocket wrote it
("unread", "archive"; the HTML's "Read Archive" heading is written "archive"):

    2024-03-02 How to keep a sourdough starter <https://example.org/s> [baking, bread] (archive)

No word of this script's own goes on every line (no "saved", no "archived"):
the kernel serves a passage holding half a question's words, so a word on
every line would answer "what did I save about volcanoes" with an unrelated
article. A title that is blank or is the address itself is written as just
the address; tags are left out when there are none, the status when Pocket
gave none; an article with no time_added starts "undated".

Each line is a paragraph of its own, a blank line between, so the kernel's
`chunks` makes each article one passage: "that sourdough article" is held by
that one line and served with its own date, never in a run of other
articles' titles. The lines go oldest
first, undated ones at the top, because the kernel dates a passage by the
latest date at or above it in its file: newest first, every article would wear
the newest one's date.

A .zip (Pocket emailed `pocket.zip`) is read without unpacking it: every Pocket
CSV or HTML file in it, hidden members and `__MACOSX` left out, goes into one
mirror, `<zip path>.txt`, so there is still one .txt per file read. Loose .csv
and .html files are read too. Pocket's annotations file in the zip is left
alone: its shape is not documented anywhere this could check.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file that is not Pocket's is left alone and not
counted; one that cannot be read, or is Pocket's with no articles, is skipped
and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import csv
import io
import os
import sys
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

HEADER = ["title", "url", "time_added", "tags", "status"]
SECTIONS = {"unread": "unread", "read archive": "archive"}
BIGGEST = 64 * 1024 * 1024  # bytes of one zip member read


class NotPocket(Exception):
    """A file that is not Pocket's export: left alone, not counted."""


def day(stamp: str) -> str:
    """The UTC day of a Unix time, or "" when it isn't one."""
    try:
        t = int(stamp.strip())
        return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
    except (ValueError, OverflowError, OSError):
        return ""


def line(title: str, url: str, stamp: str, tags: list[str], status: str) -> str:
    title, url = " ".join(title.split()), url.strip()
    what = url if not title or title == url else f"{title} <{url}>" if url else title
    out = f"{day(stamp) or 'undated'} {what}"
    kept = [t for t in (" ".join(t.split()) for t in tags) if t]
    if kept:
        out += f" [{', '.join(kept)}]"
    status = " ".join(status.split())
    return out + (f" ({status})" if status else "")


def from_csv(text: str) -> list[tuple[str, str]]:
    """(day, line) for each row of a 2025 export CSV."""
    rows = csv.reader(io.StringIO(text.lstrip("﻿"), newline=""))
    if next(rows, None) != HEADER:
        raise NotPocket
    out = []
    for row in rows:
        title, url, stamp, tags, status = (row + [""] * 5)[:5]
        if not (title.strip() or url.strip()):
            continue
        out.append((day(stamp), line(title, url, stamp, tags.split("|"), status)))
    return out


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[tuple[str, str]] = []
        self.sections: set[str] = set()
        self.status = ""
        self.h1: list[str] | None = None
        self.a: tuple[dict, list[str]] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "h1":
            self.h1 = []
        elif tag == "a":
            self.a = ({k: v or "" for k, v in attrs}, [])

    def handle_endtag(self, tag):
        if tag == "h1" and self.h1 is not None:
            name = " ".join("".join(self.h1).split()).lower()
            self.h1 = None
            self.status = SECTIONS.get(name, "")
            if name in SECTIONS:
                self.sections.add(name)
        elif tag == "a" and self.a is not None:
            attrs, text = self.a
            self.a = None
            if "time_added" in attrs and self.sections:
                url, stamp = attrs.get("href", ""), attrs["time_added"]
                tags = attrs.get("tags", "").split(",")
                title = "".join(text)
                if title.strip() or url.strip():
                    self.items.append(
                        (day(stamp), line(title, url, stamp, tags, self.status))
                    )

    def handle_data(self, data):
        if self.h1 is not None:
            self.h1.append(data)
        if self.a is not None:
            self.a[1].append(data)


def from_html(text: str) -> list[tuple[str, str]]:
    """(day, line) for each link of a ril_export.html."""
    parser = _Links()
    parser.feed(text)
    parser.close()
    if not parser.sections or "time_added=" not in text:
        raise NotPocket
    return parser.items


def read_one(name: str, data: bytes) -> list[tuple[str, str]]:
    text = data.decode("utf-8-sig")
    if name.lower().endswith(".csv"):
        return from_csv(text)
    return from_html(text)


def hidden(member: str) -> bool:
    return any(p.startswith(".") or p == "__MACOSX" for p in member.split("/"))


def read_zip(data: bytes) -> list[tuple[str, str]]:
    out, found = [], False
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            name = info.filename
            if info.is_dir() or hidden(name) or not name.lower().endswith(MEMBERS):
                continue
            if info.file_size > BIGGEST:
                continue
            try:
                out += read_one(name, z.read(info))
                found = True
            except (NotPocket, UnicodeDecodeError, csv.Error):
                continue
    if not found:
        raise NotPocket
    return out


def convert(name: str, data: bytes) -> str | None:
    """The mirror of one file: its articles oldest first, a blank line between,
    or None for a Pocket export with none. Raises NotPocket for another file."""
    items = read_zip(data) if name.lower().endswith(".zip") else read_one(name, data)
    if not items:
        return None
    items = sorted(items, key=lambda it: it[0])  # stable: same day, export order
    return "\n\n".join(text for _, text in items) + "\n"


MEMBERS = (".csv", ".html", ".htm")
EXTS = MEMBERS + (".zip",)
ERRORS = (OSError, UnicodeDecodeError, ValueError, csv.Error, zipfile.BadZipFile)

USAGE = "usage: pocket.py mirror --from FOLDER --to MIRROR"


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


# differs on purpose: it reads only a Pocket export, by name and what it holds
def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = convert(path.name, path.read_bytes())
            if text is None:
                skipped += 1
                continue
            write_parts(dst, rel.as_posix(), text)
        except NotPocket:
            continue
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
