r"""places.py: KML, GeoJSON and GPX files: each place's name, note and coordinates. Python 3.9+.

    python adapters/stdlib/places/places.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .kml, .geojson and .gpx files (hidden folders and files
skipped) and writes each place as a paragraph, so a question about a place
finds its name, what you wrote about it and where it is:

    place: Allotment (Leeds / Plots)
    note: Plot 14, the gate sticks.
    at 53.80080, -1.54910

KML: each Placemark with its name, its description (the HTML taken off) and
the folders it is in. GeoJSON: each Feature, named by its name, title or label
property, with its description or note and its coordinates. GPX: waypoints,
routes and tracks, with their name, description and comment. A point's
coordinates are written as latitude then longitude; a line or an area is
written as its kind and its first point ("line of 120 points from ..."). A
place with no name is called "unnamed place".

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file with no place, or that cannot be read, is skipped
and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import html
import json
import re
import xml.etree.ElementTree as ET
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

TAGS = re.compile(r"<[^>]+>")
NOTE_KEYS = (
    "description",
    "desc",
    "note",
    "notes",
    "comment",
    "cmt",
    "text",
    "address",
)
NAME_KEYS = ("name", "title", "label", "Name")


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def clean(text: str | None) -> str:
    return " ".join(html.unescape(TAGS.sub(" ", text or "")).split())


def point(lat: float, lon: float) -> str:
    return f"{lat:.5f}, {lon:.5f}"


def shape(kind: str, coords: list[tuple[float, float]]) -> str:
    if not coords:
        return ""
    if kind in ("point", ""):
        return "at " + point(*coords[0])
    word = "area" if kind == "polygon" else "line"
    return f"{word} of {len(coords)} points from {point(*coords[0])}"


def kml_coords(text: str | None) -> list[tuple[float, float]]:
    out = []
    for token in (text or "").split():
        parts = token.split(",")
        if len(parts) >= 2:
            out.append((float(parts[1]), float(parts[0])))
    return out


def kml(data: bytes) -> list[tuple[str, str, str, str]]:
    root = ET.fromstring(data)
    found: list[tuple[str, str, str, str]] = []

    def walk(node: ET.Element, path: list[str]) -> None:
        for child in node:
            kind = local(child.tag)
            if kind in ("Folder", "Document"):
                title = next(
                    (clean(c.text) for c in child if local(c.tag) == "name"), ""
                )
                walk(child, path + [title] if title else path)
            elif kind == "Placemark":
                name = note = where = ""
                for c in child.iter():
                    t = local(c.tag)
                    if t == "name" and not name and c is not child:
                        name = clean(c.text)
                    elif t == "description" and not note:
                        note = clean(c.text)
                    elif (
                        t in ("Point", "LineString", "LinearRing", "Polygon")
                        and not where
                    ):
                        pts = [
                            x
                            for cc in c.iter()
                            if local(cc.tag) == "coordinates"
                            for x in kml_coords(cc.text)
                        ]
                        where = shape(
                            "polygon"
                            if t in ("Polygon", "LinearRing")
                            else "point"
                            if t == "Point"
                            else "line",
                            pts,
                        )
                found.append((name, " / ".join(path), note, where))

    walk(root, [])
    return found


def geo_coords(geom: dict) -> tuple[str, list[tuple[float, float]]]:
    kind = str(geom.get("type", "")).lower()
    raw = geom.get("coordinates")
    pts: list[tuple[float, float]] = []

    def flat(c) -> None:
        if (
            isinstance(c, list)
            and len(c) >= 2
            and all(isinstance(x, (int, float)) for x in c[:2])
        ):
            pts.append((float(c[1]), float(c[0])))
        elif isinstance(c, list):
            for x in c:
                flat(x)

    if kind == "geometrycollection":
        for g in geom.get("geometries", []):
            sub_kind, sub = geo_coords(g)
            pts += sub
            kind = kind if kind != "geometrycollection" else sub_kind
    else:
        flat(raw)
    base = (
        "polygon"
        if "polygon" in kind
        else "point"
        if kind in ("point", "multipoint") and len(pts) == 1
        else "line"
        if kind
        else "point"
    )
    return base, pts


def geojson(data: bytes) -> list[tuple[str, str, str, str]]:
    doc = json.loads(data.decode("utf-8-sig"))
    feats = (
        doc.get("features")
        if doc.get("type") == "FeatureCollection"
        else [doc]
        if doc.get("type") == "Feature"
        else []
    )
    out = []
    for f in feats:
        if not isinstance(f, dict):
            continue
        props = f.get("properties") if isinstance(f.get("properties"), dict) else {}
        name = clean(next((str(props[k]) for k in NAME_KEYS if props.get(k)), ""))
        note = clean(next((str(props[k]) for k in NOTE_KEYS if props.get(k)), ""))
        kind, pts = geo_coords(f.get("geometry") or {})
        out.append((name, "", note, shape(kind, pts)))
    return out


def gpx(data: bytes) -> list[tuple[str, str, str, str]]:
    root = ET.fromstring(data)
    out = []
    for node in root:
        t = local(node.tag)
        if t not in ("wpt", "rte", "trk"):
            continue
        name = clean(next((c.text for c in node if local(c.tag) == "name"), ""))
        note = clean(
            " ".join(c.text or "" for c in node if local(c.tag) in ("desc", "cmt"))
        )
        pts = [
            (float(c.get("lat")), float(c.get("lon")))
            for c in node.iter()
            if local(c.tag) in ("wpt", "rtept", "trkpt")
            and c.get("lat")
            and c.get("lon")
        ]
        out.append(
            (
                name,
                "",
                note,
                shape("point" if t == "wpt" else "line", pts if t == "wpt" else pts),
            )
        )
    return out


def convert(data: bytes) -> str | None:
    head, lowered = data.lstrip()[:1], data.lower()
    if head == b"{":
        places = geojson(data)
    elif b"<kml" in lowered or b"<placemark" in lowered:
        places = kml(data)
    elif b"<gpx" in lowered:
        places = gpx(data)
    else:
        raise ValueError("not a places file")
    blocks = []
    for name, where_in, note, where in places:
        lines = [
            f"place: {name or 'unnamed place'}" + (f" ({where_in})" if where_in else "")
        ]
        if note:
            lines.append(f"note: {note}")
        if where:
            lines.append(where)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n" if blocks else None


EXTS = (".kml", ".geojson", ".gpx")
ERRORS = (
    OSError,
    UnicodeDecodeError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    ET.ParseError,
)

USAGE = "usage: places.py mirror --from FOLDER --to MIRROR"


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
