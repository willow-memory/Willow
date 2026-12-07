r"""evernote.py: Evernote's .enex export files: each note as plain text. Python 3.9+.

    python adapters/stdlib/evernote/evernote.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .enex files (hidden folders and files skipped) and writes each
note as a paragraph with its title, dates and tags, then its text:

    note: Allotment plan (notebook: Garden)
    created: 2024-03-03 10:15; updated: 2024-03-05 08:00
    tags: garden, plots
    from: Ada Example, https://example.org/plots
    attachments: plan.pdf, photo.jpg

    Plot 14 gets the beans.
    [x] Order seed
    [ ] Fix the gate

The notebook is the export file's name, since a .enex file is one notebook (or
a selection). The note's body is Evernote's own markup read as text: paragraphs
and line breaks kept, list items as "- ", checkboxes as [ ] and [x], and an
attachment named but not read. Dates are Evernote's UTC times written as
YYYY-MM-DD HH:MM. Notes are in the file's order; a file with several notes
gives several paragraphs.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file with no note, or that cannot be read, is skipped
and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import html.parser
import re
import xml.etree.ElementTree as ET
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

BLOCK = {
    "div",
    "p",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "tr",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "table",
    "hr",
}


class _Text(html.parser.HTMLParser):
    """An ENML body as text: blocks as lines, lists as dashes, todos as boxes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK or tag == "br":
            self.out.append("\n")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in ("td", "th"):
            self.out.append(" ")
        elif tag == "en-todo":
            self.out.append("[x] " if dict(attrs).get("checked") == "true" else "[ ] ")

    def handle_endtag(self, tag):
        if tag in BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        self.out.append(data)

    def text(self) -> str:
        lines = [" ".join(line.split()) for line in "".join(self.out).split("\n")]
        return "\n".join(line for line in lines if line)


def when(value: str | None) -> str:
    v = (value or "").strip()
    return (
        f"{v[0:4]}-{v[4:6]}-{v[6:8]} {v[9:11]}:{v[11:13]}"
        if len(v) >= 13 and v[8:9] == "T"
        else v
    )


def body(enml: str) -> str:
    parser = _Text()
    parser.feed(re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", enml))
    parser.close()
    return parser.text()


def convert(data: bytes, notebook: str = "") -> str | None:
    root = ET.fromstring(data)
    blocks = []
    for note in root.iter("note"):
        get = lambda tag: (note.findtext(tag) or "").strip()  # noqa: E731
        attrs = note.find("note-attributes")
        author = (attrs.findtext("author") or "").strip() if attrs is not None else ""
        source = (
            (attrs.findtext("source-url") or "").strip() if attrs is not None else ""
        )
        files = [
            (r.findtext("resource-attributes/file-name") or "").strip()
            for r in note.findall("resource")
        ]
        lines = [
            f"note: {get('title') or '(untitled)'}"
            + (f" (notebook: {notebook})" if notebook else "")
        ]
        dates = "; ".join(
            x
            for x in (
                f"created: {when(get('created'))}" if get("created") else "",
                f"updated: {when(get('updated'))}" if get("updated") else "",
            )
            if x
        )
        if dates:
            lines.append(dates)
        tags = [
            t.text.strip() for t in note.findall("tag") if t.text and t.text.strip()
        ]
        if tags:
            lines.append("tags: " + ", ".join(tags))
        if author or source:
            lines.append("from: " + ", ".join(x for x in (author, source) if x))
        if any(files):
            lines.append("attachments: " + ", ".join(f for f in files if f))
        text = body(get("content")) if get("content") else ""
        blocks.append("\n".join(lines) + ("\n\n" + text if text else ""))
    return "\n\n".join(blocks) + "\n" if blocks else None


EXTS = (".enex",)
ERRORS = (OSError, UnicodeDecodeError, ValueError, ET.ParseError)

USAGE = "usage: evernote.py mirror --from FOLDER --to MIRROR"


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


# differs on purpose: convert needs the note's name, for its title
def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = convert(path.read_bytes(), path.stem)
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
