"""almanac.py: an Almanac's catalog.json, as passages the kernel reads.

    python adapters/stdlib/almanac/almanac.py mirror --from FOLDER --to MIRROR

An Almanac (github.com/almanac-data: climate, health, civic and the rest) is a
catalog, not a host: each entry points at a public dataset where its publisher
keeps it. Each vertical publishes a generated `catalog.json`. Walks FOLDER for
files named `catalog.json` (in any capitalisation), skipping hidden folders and
files, so a folder of almanac checkouts mirrors them all at once.

Each entry becomes one paragraph, sorted by id:

    Global Historical Climatology Network Daily (noaa-ghcn-daily)
    Daily land surface observations from weather stations worldwide.
    publisher: NOAA NCEI
    source: https://www.ncei.noaa.gov/products/...
    status: live since 2026-07-01 (curator); licence: public-domain (US Gov work)
    link last checked: 2026-10-31, reachable, HTTP 200
    coverage: global; 1763-present; daily
    topics: temperature, precipitation, stations

The first line of the file names the catalog and how many entries it holds.
`link last checked` says what the almanac's link checker last saw: reachable
with its HTTP status, `no response`, or `not yet probed` when the probe has not
written its facts yet. The almanac's own words are kept: this never decides
whether a dataset is alive.

Each catalog is written to MIRROR at the same relative path with `.txt` added:
`climate-almanac/catalog.json` becomes
`MIRROR/climate-almanac/catalog.json.txt`. FOLDER is only read. A file that is
not a catalog (not JSON, or no `entries` list) is skipped and counted, never a
crash.

    wrote 3 files to MIRROR; skipped 1

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = "usage: almanac.py mirror --from FOLDER --to MIRROR"


def _one_line(value) -> str:
    """A field as one line: lists joined, whitespace collapsed, None as ''."""
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(_one_line(v) for v in value if v is not None)
    return " ".join(str(value).split())


def _checked(observed: dict) -> str:
    """What the link checker last wrote, in words."""
    when = _one_line(observed.get("checked")) or "never"
    reachable = observed.get("reachable")
    if reachable is True:
        status = observed.get("http_status")
        seen = f"reachable, HTTP {status}" if status is not None else "reachable"
    elif reachable is False:
        seen = "no response"
    else:
        seen = "not yet probed"
    return f"{when}, {seen}"


def entry_text(entry: dict) -> str:
    """One entry as one paragraph, its lines in a fixed order."""
    title = _one_line(entry.get("title")) or _one_line(entry.get("id"))
    lines = [f"{title} ({_one_line(entry.get('id'))})"]
    kind = _one_line(entry.get("type"))
    if kind and kind != "dataset":
        lines.append(f"kind: {kind}")
    if _one_line(entry.get("collection")):
        lines.append(f"collection: {_one_line(entry.get('collection'))}")
    if _one_line(entry.get("description")):
        lines.append(_one_line(entry.get("description")))
    if _one_line(entry.get("publisher")):
        lines.append(f"publisher: {_one_line(entry.get('publisher'))}")
    source = entry.get("source") if isinstance(entry.get("source"), dict) else {}
    if _one_line(source.get("canonical_url")):
        lines.append(f"source: {_one_line(source.get('canonical_url'))}")
    status = _one_line(entry.get("status")) or "unknown"
    since = _one_line(entry.get("status_since"))
    by = _one_line(entry.get("status_source"))
    said = status + (f" since {since}" if since else "") + (f" ({by})" if by else "")
    licence = _one_line(entry.get("license"))
    lines.append(f"status: {said}" + (f"; licence: {licence}" if licence else ""))
    observed = entry.get("observed") if isinstance(entry.get("observed"), dict) else {}
    lines.append(f"link last checked: {_checked(observed)}")
    fp = entry.get("fingerprint") if isinstance(entry.get("fingerprint"), dict) else {}
    kinds = [k for k, key in (("full", "sha256"), ("lead", "lead_hash")) if fp.get(key)]
    if kinds:
        when = _one_line(fp.get("captured")) or "an unknown date"
        lines.append(f"fingerprint: {' and '.join(kinds)} baseline taken {when}")
    for copy in entry.get("recovery") or []:
        if not isinstance(copy, dict) or copy.get("permission") == "excluded":
            continue  # excluded copies are kept for audit, never surfaced
        how = _one_line(copy.get("authenticity")) or "unrated"
        via = _one_line(copy.get("via")) or "somewhere"
        when = _one_line(copy.get("captured"))
        lines.append(f"archived copy: {how}, via {via}"
                     + (f", captured {when}" if when else "")
                     + f": {_one_line(copy.get('url'))}")  # fmt: skip
    coverage = entry.get("coverage") if isinstance(entry.get("coverage"), dict) else {}
    span = [_one_line(coverage.get(k)) for k in ("spatial", "temporal", "cadence")]
    if any(span):
        lines.append("coverage: " + "; ".join(s for s in span if s))
    if _one_line(entry.get("topics")):
        lines.append(f"topics: {_one_line(entry.get('topics'))}")
    return "\n".join(lines) + "\n\n"


def catalog_text(raw: bytes) -> str | None:
    """The mirror text for a catalog.json, or None if it is not a catalog."""
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        return None
    entries = [e for e in data["entries"] if isinstance(e, dict)]
    entries.sort(key=lambda e: _one_line(e.get("id")))
    name = _one_line(data.get("name")) or "an almanac"
    head = (
        f"almanac: {name}, {len(entries)} entr{'y' if len(entries) == 1 else 'ies'}\n\n"
    )
    return head + "".join(entry_text(e) for e in entries)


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


# differs on purpose: it reads only an Almanac's catalog.json
def _sources(folder: Path) -> list[Path]:
    """catalog.json files under `folder`, sorted by relative path. Hidden
    folders and files are skipped; symlinked folders are not followed."""
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if (
                not name.startswith(".")
                and name.lower() == "catalog.json"
                and p.is_file()
            ):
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


# differs on purpose: catalog_text skips what isn't a catalog, so only OSError is left to catch
def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = catalog_text(path.read_bytes())
            if text is None:
                skipped += 1
                continue
            write_parts(dst, rel.as_posix(), text)
        except OSError:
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
