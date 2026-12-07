r"""man_pages.py: Man pages as plain text. Python 3.9+.

    python adapters/stdlib/man-pages/man_pages.py mirror --from FOLDER --to MIRROR

Walks FOLDER for man pages: files named like `ls.1`, `printf.3` or `intro.7`,
with a section number from 1 to 8, and the same gzipped (`ls.1.gz`, as
`/usr/share/man` keeps them), hidden folders and files skipped. Point it at
your system's man directory to ask your own machine's documentation. Each page
is written as the text a reader sees:

    ls(1)

    NAME
    ls - list directory contents

    SYNOPSIS
    ls [OPTION]... [FILE]...

    DESCRIPTION
    List information about the FILEs (the current directory by default).

The `.TH` line gives the title, section headings are kept on their own line,
and the font changes, hyphen and dash escapes, quotes and the usual macros (.B,
.I, .BR, .TP, .IP, .PP, .RS, .nf) are read as the words they hold; comments,
macro definitions and the other roff requests are dropped. A gzipped page is
read to 10 MB; a page with no text is skipped and counted. A page that is a
plain `.so` redirect to another is skipped.

Each file is written to MIRROR at the same relative path with `.txt` added
(`ls.1.gz.txt`). FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import gzip
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

BIGGEST = 10 * 1024 * 1024
ESCAPES = [
    (re.compile(r"\\f(?:\([A-Za-z0-9]{2}|\[[^\]]*\]|[A-Za-z0-9])"), ""),
    (re.compile(r"\\\*\((?:lq|Lq)"), "\u201c"), (re.compile(r"\\\*\((?:rq|Rq)"), "\u201d"),
    (re.compile(r"\\\((?:em)"), "\u2014"), (re.compile(r"\\\((?:en)"), "\u2013"),
    (re.compile(r"\\\((?:aq|cq)"), "'"), (re.compile(r"\\\((?:lq|oq)"), "\u201c"), (re.compile(r"\\\((?:rq)"), "\u201d"),
    (re.compile(r"\\\(co"), "\u00a9"), (re.compile(r"\\\(bu"), "\u2022"), (re.compile(r"\\\(hy"), "-"),
    (re.compile(r"\\[&|^c%]"), ""), (re.compile(r"\\[- ]"), lambda m: "-" if m.group(0) == "\\-" else " "),
    (re.compile(r"\\e"), lambda m: "\\"), (re.compile(r"\\\\"), lambda m: "\\"),
]  # fmt: skip
FONT_MACROS = {"B", "I", "SM", "SB", "BR", "BI", "IB", "IR", "RB", "RI"}


def words(line: str) -> list[str]:
    """The arguments of a request, quotes honoured."""
    return [
        a
        for a in re.findall(r'"((?:[^"]|"")*)"|(\S+)', line)
        for a in [a[0].replace('""', '"') if a[0] else a[1]]
    ]


def plain(text: str) -> str:
    for rx, repl in ESCAPES:
        text = rx.sub(repl, text)
    return text


def convert(data: bytes) -> str | None:
    if data[:2] == b"\x1f\x8b":
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:
            data = g.read(BIGGEST + 1)
        if len(data) > BIGGEST:
            return None
    lines = data.decode("utf-8", errors="replace").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    para: list[str] = []
    state = {"title": "", "skip": False, "nofill": False, "tag": False}

    def flush() -> None:
        if para:
            out.append(" ".join(para))
            para.clear()

    def add(text: str) -> None:
        text = " ".join(text.split())
        if not text:
            return
        if state["nofill"] or state["tag"]:
            flush()
            out.append(text)
            state["tag"] = False
        else:
            para.append(text)

    for raw in lines:
        if state["skip"]:
            state["skip"] = raw.strip() != ".."
            continue
        if raw.startswith(('.\\"', "'\\\"", '\\"')) or raw.strip() in (".", "'"):
            continue
        if not raw.startswith((".", "'")):
            add(plain(raw))
            continue
        parts = raw[1:].strip().split(None, 1)
        if not parts:
            continue
        req, rest = parts[0], parts[1] if len(parts) > 1 else ""
        args = words(rest)
        if req in ("de", "de1"):
            state["skip"] = True
        elif req == "TH" and args:
            state["title"] = (
                f"{plain(args[0])}({plain(args[1])})"
                if len(args) > 1
                else plain(args[0])
            )
        elif req in ("SH", "SS", "Sh", "Ss"):
            flush()
            out += ["", " ".join(plain(" ".join(args)).split())]
        elif req in ("PP", "P", "LP", "HP", "Pp", "TQ"):
            flush()
            out.append("")
        elif req == "TP":
            flush()
            out.append("")
            state["tag"] = True
        elif req == "IP":
            flush()
            out.append("")
            if args:
                out.append(" ".join(plain(args[0]).split()))
        elif req in FONT_MACROS and args:
            joined = (
                "".join(plain(a) for a in args)
                if req in ("BR", "BI", "IB", "IR", "RB", "RI")
                else " ".join(plain(a) for a in args)
            )
            add(joined)
        elif req in ("br",):
            flush()
        elif req == "sp":
            flush()
            out.append("")
        elif req in ("nf", "EX"):
            flush()
            state["nofill"] = True
        elif req in ("fi", "EE"):
            flush()
            state["nofill"] = False
    flush()
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    if not body:
        return None
    return (state["title"] + "\n\n" if state["title"] else "") + body + "\n"


EXTS = (
    ".1",
    ".2",
    ".3",
    ".4",
    ".5",
    ".6",
    ".7",
    ".8",
    ".1.gz",
    ".2.gz",
    ".3.gz",
    ".4.gz",
    ".5.gz",
    ".6.gz",
    ".7.gz",
    ".8.gz",
)
ERRORS = (OSError, UnicodeDecodeError, ValueError, EOFError)

USAGE = "usage: man_pages.py mirror --from FOLDER --to MIRROR"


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


def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = convert(path.read_bytes())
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
