r"""home_sensors.py: Home Assistant's history export: sensor readings as daily numbers. Python 3.9+.

    python adapters/stdlib/home-sensors/home_sensors.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .json files that are a Home Assistant history (what
`/api/history/period` returns: a list with one list of state objects for each
entity; hidden folders and files skipped; any other JSON skipped and counted)
and writes a comma-separated table with a header and one row for each day,
oldest first, the form the [readings](../readings/) add-on reads for "what
moved this week":

    date,Kitchen temperature (C),Hall humidity (%)
    2024-03-02,21.4,48.5
    2024-03-03,20.9,

Each column is one entity, headed by its friendly name (else its entity id) and
the unit it reports in; each cell is the mean of that day's numeric states,
to one decimal place. States that are not numbers (on, off, unavailable,
unknown) are ignored, and an entity with no number at all is left out. The day
is the state's `last_changed` day as the file writes it. Attributes, events
and the rest are not copied.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402


def text(v: object) -> str:
    return " ".join(v.replace(",", " ").split()) if isinstance(v, str) else ""


def column(states: list[dict]) -> str:
    """A column's header: the entity's friendly name (else its id) and its unit."""
    first = next(
        (
            s
            for s in states
            if isinstance(s, dict) and isinstance(s.get("entity_id"), str)
        ),
        {},
    )
    attrs = next(
        (
            s["attributes"]
            for s in states
            if isinstance(s, dict)
            and isinstance(s.get("attributes"), dict)
            and (
                s["attributes"].get("friendly_name")
                or s["attributes"].get("unit_of_measurement")
            )
        ),
        {},
    )
    name = text(attrs.get("friendly_name")) or text(first.get("entity_id")) or "sensor"
    unit = text(attrs.get("unit_of_measurement"))
    return f"{name} ({unit})" if unit else name


def tenth(x: float) -> str:
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def convert(data: bytes) -> str | None:
    doc = json.loads(data.decode("utf-8-sig"))
    if not (
        isinstance(doc, list)
        and doc
        and all(isinstance(g, list) for g in doc)
        and any(isinstance(s, dict) and "entity_id" in s for g in doc for s in g)
    ):
        return None
    heads: list[str] = []
    days: dict[str, dict[str, list[float]]] = {}
    for group in doc:
        values: dict[str, list[float]] = {}
        for s in group:
            if not isinstance(s, dict) or not isinstance(s.get("state"), str):
                continue
            stamp = s.get("last_changed") or s.get("last_updated")
            try:
                v = float(s["state"])
            except ValueError:
                continue
            if (
                v == v
                and isinstance(stamp, str)
                and re.match(r"\d{4}-\d{2}-\d{2}", stamp)
            ):
                values.setdefault(stamp[:10], []).append(v)
        if values:
            head = column(group)
            while head in heads:
                head += "*"
            heads.append(head)
            for day, vs in values.items():
                days.setdefault(day, {})[head] = vs
    if not heads:
        return None
    rows = [
        d
        + ","
        + ",".join(
            tenth(sum(days[d][h]) / len(days[d][h])) if h in days[d] else ""
            for h in heads
        )
        for d in sorted(days)
    ]
    return "date," + ",".join(heads) + "\n" + "\n".join(rows) + "\n"


EXTS = (".json",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: home_sensors.py mirror --from FOLDER --to MIRROR"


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
