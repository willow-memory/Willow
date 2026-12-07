"""month_first.py: dates written month first, mirrored with their ISO form beside them.

    python adapters/stdlib/month-first/month_first.py mirror --from FOLDER --to MIRROR

The kernel reads 10/24/2026, since 24 can't be a month, but never 11/03/2026,
which reads either way, and never `Oct 24, 2026` or a two-digit year. This is
for a folder whose writer you know: an American's letters, a US court's
papers. Each text file (.txt, .md, .html) is written into MIRROR with every
month-first date followed by its ISO form, so the kernel and the add-ons that
read dates (timeline, gaps, coming-up) can place it:

    Hearing moved to 11/03/2026 [2026-11-03]; filed Oct. 2nd, 2026 [2026-10-02].

What it reads: 11/03/2026, 11/03/26, Nov 3, 2026, November 3 2026 and Nov. 3rd,
2026. A two-digit year 70 to 99 is the 1900s, 00 to 69 the 2000s. A date that
isn't one (13/03/2026, Feb 30, 2026), or falls outside 1900 to 2099, is left
as it is. The original text stays; a page's tags are dropped, as the kernel
drops them. A date already followed by its ISO form is not marked again.

A file whose own dates say day first (13/03/2026 reads no other way) is not
the folder you said it was: its numbered dates are left as they are and the
file named, as chats leaves a file that contradicts its flag. Its dates in
words (Nov 3, 2026) still gain their ISO form, as they read only one way.

Every text file is written, marked or not, so MIRROR is a whole folder to
build a box from. A file that isn't UTF-8 is skipped and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import json
import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

TEXT = (".txt", ".md")
PAGE = (".html", ".htm")
MONTHS = {
    name: number
    for number, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        1,
    )
    for name in names
}
MARKED = r"(?! \[\d{4}-\d{2}-\d{2}\])"
# 11/03/2026 or 11/03/26: whole numbers, not part of a path or a longer run
NUMBERS = re.compile(r"(?<![\w/.-])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\w/])" + MARKED)
# Nov 3, 2026 / November 3 2026 / Nov. 3rd, 2026
WORDS = re.compile(
    r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
    r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b" + MARKED,
    re.IGNORECASE,
)


def iso(year: str, month: int, day: int) -> str | None:
    """The date as YYYY-MM-DD, or None when it isn't one the kernel reads."""
    y = int(year)
    if len(year) == 2:
        y += 1900 if y >= 70 else 2000
    if not 1900 <= y <= 2099:
        return None
    try:
        return dt.date(y, month, day).isoformat()
    except ValueError:
        return None


def day_first(text: str) -> bool:
    """`text`'s own dates say day first: one reads only that way (13/03/2026)."""
    return any(
        int(m[1]) > 12 and iso(m[3], int(m[2]), int(m[1]))
        for m in NUMBERS.finditer(text)
    )


def mark(text: str) -> tuple[str, int, bool]:
    """`text` with each month-first date's ISO form after it, how many, and
    whether its own dates say day first, so its numbered ones are left."""
    count = 0
    dmy = day_first(text)

    def beside(m: re.Match, got: str | None) -> str:
        nonlocal count
        if got is None:
            return m[0]
        count += 1
        return f"{m[0]} [{got}]"

    if not dmy:
        text = NUMBERS.sub(lambda m: beside(m, iso(m[3], int(m[1]), int(m[2]))), text)
    text = WORDS.sub(
        lambda m: beside(m, iso(m[3], MONTHS[m[1].lower()], int(m[2]))), text
    )
    return text, count, dmy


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


def sources(root: Path) -> list[Path]:
    """Every file under `root`, skipping hidden names, sorted by path."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            full = Path(dirpath, name)
            if (
                not name.startswith(".")
                and full.is_file()
                and not _goes_out(full, root)
            ):
                found.append(full.relative_to(root))
    return sorted(found, key=lambda p: p.as_posix())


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


def mirror(folder: Path, to: Path) -> int:
    if not folder.is_dir():
        print(f"refused: {folder} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    src, dst = folder.resolve(), to.resolve()
    if dst == src or src in dst.parents or dst in src.parents:
        print(
            "refused: MIRROR and FOLDER must not be inside each other", file=sys.stderr
        )
        return kernel.REFUSED
    if to.exists() and not to.is_dir():
        print(f"refused: {to} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    written = skipped = dates = dmy = 0
    for rel in sources(src):
        suffix = rel.suffix.lower()
        if suffix not in TEXT + PAGE:
            continue
        try:
            text = (src / rel).read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError:
            skipped += 1
            print(f"skipped {escaped(rel.as_posix())}: not UTF-8", file=sys.stderr)
            continue
        except OSError as why:
            skipped += 1
            print(
                f"skipped {escaped(rel.as_posix())}: {escaped(str(why))}",
                file=sys.stderr,
            )
            continue
        if suffix in PAGE:
            text = kernel.html_text(text)
        text, n, says = mark(text)
        dates += n
        if says:
            dmy += 1
            print(f"day first: {escaped(rel.as_posix())}, its numbered dates left as they are", file=sys.stderr)  # fmt: skip
        write_parts(to, rel.as_posix(), text)
        written += 1
    print(f"{dates} month-first dates given their ISO form")
    if dmy:
        print(f"{dmy} files whose own dates say day first: their numbered dates left")
    print(f"wrote {written} files to {to}; skipped {skipped}")
    return kernel.ALIVE if written else kernel.ESCALATE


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
    ap = argparse.ArgumentParser(
        prog="month_first.py", description=__doc__.split("\n")[0]
    )
    verbs = ap.add_subparsers(dest="verb", required=True)
    m = verbs.add_parser("mirror", help="write each text file with ISO dates beside")
    m.add_argument("--from", dest="folder", required=True, type=Path)
    m.add_argument("--to", dest="to", required=True, type=Path)
    args = ap.parse_args(argv)
    return mirror(args.folder, args.to)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
