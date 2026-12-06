r"""bank.py: Bank CSV and OFX statements as dated lines, with spending by month. Python 3.9+.

    python adapters/stdlib/bank/bank.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .ofx and .qfx statements and .csv files that are a bank
statement (hidden folders and files skipped; any other CSV skipped and counted)
and writes each transaction, oldest first, as a dated line, then the months:

    2024-03-02  -45.20  TESCO STORES 3241
    2024-03-05  2000.00  ACME PAYROLL

    monthly totals
    2024-03  spent 45.20  received 2000.00  net 1954.80  (2 transactions)

An OFX or QFX statement is read by its `STMTTRN` entries (date posted, amount,
name and memo), in the SGML form banks usually send or in XML. A CSV is a
statement when its header has, in any case, a date column (`Date`, `Transaction
Date`, `Posted Date` or `Booking Date`), a description (`Description`, `Details`, `Memo`,
`Payee`, `Narrative` or `Name`) and either one signed `Amount` or a pair of money
out and money in columns (`Debit`/`Credit`, `Paid out`/`Paid in`, `Money
out`/`Money in`). A date is read as the kernel reads one, so a date that reads
either way round (03/04/2024) is never guessed: that row is written without a day
and is left out of the months. A negative amount is money spent. Account
numbers, balances and the rest are not copied.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import csv
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

DATES = ("Date", "Transaction Date", "Posted Date", "Booking Date")
NAMES = ("Description", "Details", "Memo", "Payee", "Narrative", "Name")
OUT_IN = (
    ("Debit", "Credit"),
    ("Paid out", "Paid in"),
    ("Money out", "Money in"),
    ("Withdrawals", "Deposits"),
)
LEAF = re.compile(r"<([A-Z0-9.]+)>([^<\r\n]*)")


def words(v: object) -> str:
    return " ".join(v.split()) if isinstance(v, str) else ""


def amount(v: object) -> float | None:
    s = words(v).replace(",", "").replace("£", "").replace("$", "").replace("€", "")
    neg = s.startswith("(") and s.endswith(")")
    try:
        x = float(s.strip("()"))
    except ValueError:
        return None
    return -x if neg else x if x == x else None


def iso(v: object) -> str:
    d = kernel.newest(words(v)[:10])
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else ""


def from_ofx(text: str) -> list[tuple[str, float, str]]:
    out = []
    for block in re.split(r"<STMTTRN>", text)[1:]:
        block = block.split("</STMTTRN>")[0]
        fields = {k: v.strip() for k, v in LEAF.findall(block)}
        posted = re.match(r"(\d{4})(\d{2})(\d{2})", fields.get("DTPOSTED", ""))
        value = amount(fields.get("TRNAMT"))
        label = words(
            " ".join(x for x in (fields.get("NAME", ""), fields.get("MEMO", "")) if x)
        )
        if value is not None:
            out.append(("-".join(posted.groups()) if posted else "", value, label))
    return out


def from_csv(text: str) -> list[tuple[str, float, str]]:
    reader = csv.DictReader(io.StringIO(text))
    named = {h.strip().lower(): h for h in reader.fieldnames or []}

    def col(name: str) -> str:
        """The header as the file writes it, for a column named in any case."""
        return named.get(name.lower(), "")

    date_col = next((col(c) for c in DATES if col(c)), "")
    name_col = next((col(c) for c in NAMES if col(c)), "")
    amount_col = col("Amount")
    pair = next(((col(a), col(b)) for a, b in OUT_IN if col(a) and col(b)), None)
    if not (date_col and name_col and (amount_col or pair)):
        return []
    out = []
    for r in reader:
        if amount_col and amount(r.get(amount_col)) is not None:
            value = amount(r.get(amount_col))
        elif pair:
            spent, got = amount(r.get(pair[0])), amount(r.get(pair[1]))
            value = (
                (got or 0) - abs(spent or 0)
                if spent is not None or got is not None
                else None
            )
        else:
            value = None
        if value is not None and words(r.get(name_col)):
            out.append((iso(r.get(date_col)), value, words(r.get(name_col))))
    return out


def convert(data: bytes) -> str | None:
    text = data.decode(
        "utf-8-sig", errors="replace" if b"<STMTTRN>" in data[:200000] else "strict"
    )
    rows = from_ofx(text) if "<STMTTRN>" in text else from_csv(text)
    if not rows:
        return None
    rows.sort(key=lambda r: r[0])
    lines = [
        f"{d}  {v:.2f}  {name}" if d else f"{v:.2f}  {name}" for d, v, name in rows
    ]
    months: dict[str, list[float]] = {}
    for d, v, _name in rows:
        if d:
            months.setdefault(d[:7], []).append(v)
    if months:
        lines += ["", "monthly totals"]
        for m in sorted(months):
            vs = months[m]
            spent, got = -sum(v for v in vs if v < 0), sum(v for v in vs if v > 0)
            lines.append(
                f"{m}  spent {spent:.2f}  received {got:.2f}  net {got - spent:.2f}  ({len(vs)} transaction{'s' if len(vs) != 1 else ''})"
            )
    return "\n".join(lines) + "\n"


EXTS = (".csv", ".ofx", ".qfx")
ERRORS = (OSError, UnicodeDecodeError, ValueError, csv.Error)

USAGE = "usage: bank.py mirror --from FOLDER --to MIRROR"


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
