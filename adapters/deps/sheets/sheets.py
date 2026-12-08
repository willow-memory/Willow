"""sheets.py: spreadsheets with formulas, number formats and notes kept.

    python adapters/deps/sheets/sheets.py mirror --from FOLDER --to MIRROR

Needs openpyxl (MIT), pinned in requirements.txt beside this file:

    pip install -r adapters/deps/sheets/requirements.txt

The office add-on reads a spreadsheet's stored values. This reads what a
person sees and what made it: for each .xlsx or .xlsm under FOLDER it writes
`MIRROR/<same relative path>.txt`, one passage a sheet, headed `== sheet
NAME` (`== sheet NAME (hidden)` for one hidden), one line a row, each cell
named by its address and shown as its number format shows it:

    == sheet Budget
    A1 Item | B1 Cost | C1 Due
    A2 Rent | B2 £1,200.00 | C2 2026-03-01
    A4 Total | B4 £1,450.50 =SUM(B2:B3)
    note B4 (Ana): check the deposit

A formula follows the value it last gave (the file's own cached result; a
file saved by a program that doesn't keep one shows the formula alone). A
date is written YYYY-MM-DD, whatever its format, so the kernel reads it as a
date. Notes on cells come after the rows. Macros are never run: openpyxl
doesn't run them, and this reads the file only.

The contract every file reader shares: FOLDER is walked in sorted order,
skipping hidden files and folders; nothing is written inside FOLDER and no
original is changed; MIRROR inside FOLDER, or FOLDER inside MIRROR, is
refused; the same file always gives the same bytes; a file that can't be
read (corrupt, or encrypted) is skipped and counted, never a crash.

If openpyxl isn't installed it refuses and names the install; it never skips
quietly. Exit codes, the kernel's: 0 wrote at least one file; 42 nothing
readable; 2 refused.
"""

from __future__ import annotations

import json
import datetime as dt
import os
import re
import sys
import warnings
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

INSTALL = "pip install -r adapters/deps/sheets/requirements.txt"
KINDS = (".xlsx", ".xlsm")
#: a bracket in a number format: a currency [$€-407] keeps its symbol; a
#: colour, a condition or a locale ([Red], [>=100], [$-409]) shows nothing
BRACKET = re.compile(r"\[\$([^\]-]*)[^\]]*\]|\[[^\]]*\]")
QUOTED = re.compile(r'"([^"]*)"')


def plain(v: float) -> str:
    """A number as Excel's General shows it: 3, not 3.0; 0.1, not 0.1000001."""
    if float(v).is_integer() and abs(v) < 1e15:
        return str(int(v))
    return f"{v:.15g}"


def number(v: float, fmt: str) -> str:
    """`v` as the first section of number format `fmt` shows it: decimals,
    thousands, percent, a currency or other text around it, scientific. A
    negative number takes a minus whatever the format's own negative section
    says; one it can't read (fractions, a lone `@`) shows as General."""
    section = fmt.split(";")[0]
    section = BRACKET.sub(lambda m: m.group(1) or "", section)
    section = QUOTED.sub(lambda m: m.group(1).replace("0", "\0"), section)
    section = re.sub(r"_.|\*.", "", section).replace("\\", "")
    digits = re.search(r"[0#?][0#?,.]*(?:E[+-][0#]+)?%?", section)
    if not digits or "?" in digits.group(0) or "/" in section:
        return plain(v)
    pat = digits.group(0)
    head = section[: digits.start()].replace("\0", "0")
    tail = section[digits.end() :].replace("\0", "0")
    if pat.endswith("%") or "%" in tail:
        v, pat = v * 100, pat.rstrip("%")
    places = len(pat.split(".")[1].split("E")[0]) if "." in pat else 0
    if "E" in pat:
        shown = f"{abs(v):.{places}E}"
    else:  # half away from zero, as Excel rounds: 2.5 shows as 3, not 2
        d = Decimal(repr(abs(v))).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
        shown = f"{d:{',' if ',' in pat.split('.')[0] else ''}.{places}f}"
    sign = "-" if v < 0 and float(shown.replace(",", "").split("E")[0]) else ""
    return f"{sign}{head}{shown}{'%' if digits.group(0).endswith('%') else ''}{tail}".strip()


def shown(v, fmt: str) -> str:
    """A cell's value as a person reads it; "" for an empty one."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, dt.datetime):
        if (v.hour, v.minute, v.second) == (0, 0, 0):
            return v.date().isoformat()
        return v.isoformat(sep=" ", timespec="seconds")
    if isinstance(v, (dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, dt.timedelta):
        return str(v)
    if isinstance(v, (int, float)):
        return plain(v) if fmt in ("General", "@", "") else number(v, fmt)
    return " ".join(str(v).split())


def formula(c) -> str:
    """The cell's formula, from `=`, or ""."""
    v = getattr(c.value, "text", c.value)  # an array formula keeps it in .text
    if c.data_type != "f" or not isinstance(v, str) or not v.strip("= "):
        return ""
    return v if v.startswith("=") else "=" + v


def as_text(path: Path) -> str:
    """Every sheet's passage, or raises: corrupt, or not a workbook."""
    import openpyxl

    with warnings.catch_warnings():  # an unknown extension is noise, not news
        warnings.simplefilter("ignore")
        made = openpyxl.load_workbook(path, data_only=False)
        gave = openpyxl.load_workbook(path, data_only=True)
    out = []
    for ws in made.worksheets:
        values = gave[ws.title]
        head = f"== sheet {ws.title}"
        if ws.sheet_state != "visible":
            head += " (hidden)"
        lines, notes = [head], []
        for row in ws.iter_rows():
            cells = []
            for c in row:
                f = formula(c)
                value = values[c.coordinate].value if f else c.value
                text = " ".join(x for x in (shown(value, c.number_format), f) if x)
                if text:
                    cells.append(f"{c.coordinate} {text}")
                if c.comment is not None and c.comment.text.strip():
                    who = f" ({c.comment.author.strip()})" if c.comment.author else ""
                    body = " ".join(c.comment.text.split())
                    notes.append(f"note {c.coordinate}{who}: {body}")
            if cells:
                lines.append(" | ".join(cells))
        out.append("\n".join(lines + notes))
    return "\n\n".join(out) + "\n"


def inside(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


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


def mirror(src: Path, dst: Path) -> int:
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print(f"refused: sheets needs openpyxl: {INSTALL}", file=sys.stderr)
        return kernel.REFUSED
    src, dst = src.resolve(), dst.resolve()
    if not src.is_dir():
        print(f"refused: {src} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    if inside(dst, src) or inside(src, dst):
        print(
            "refused: the mirror and the folder can't be inside each other",
            file=sys.stderr,
        )
        return kernel.REFUSED
    wrote = skipped = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in KINDS:
            continue
        if any(part.startswith((".", "~$")) for part in rel.parts):
            continue  # ~$budget.xlsx is Excel's lock file while it's open
        if _goes_out(p, src):
            skipped += 1
            continue
        try:
            text = as_text(p)
        except Exception:  # openpyxl raises many kinds for a damaged file
            skipped += 1
            continue
        write_parts(dst, rel.as_posix(), text)
        wrote += 1
    print(f"wrote {wrote} files to {dst}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


def main(argv: list[str]) -> int:
    if (
        len(argv) == 5
        and argv[0] == "mirror"
        and argv[1] == "--from"
        and argv[3] == "--to"
    ):
        return mirror(Path(argv[2]), Path(argv[4]))
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    raise SystemExit(main(sys.argv[1:]))
