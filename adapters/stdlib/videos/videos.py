"""videos.py: when and where each video clip was recorded, and how long it
runs, as dated lines in a mirror. Python 3.9+, standard library only.

    python adapters/stdlib/videos/videos.py mirror --from FOLDER --to MIRROR

For each clip under FOLDER (.mp4, .mov, .m4v, .3gp, .3g2: the ISO and
QuickTime family a phone or camera writes) it reads the details the device
wrote into the file's header, never its pictures or sound, and writes
`MIRROR/<same relative path>.txt`, one passage:

    2024-07-14 09:32:10 rallies/clip.mov
    local time, UTC-05:00
    at 48.858400 N, 2.294500 E
    camera Apple iPhone 12
    runs 2 min 14 s

The first line is its date and time. A phone's own creation date carries
its clock's offset, written on the second line; without one, the time is
the header's, which the format says is UTC (some cameras set it to their
own clock instead, and nothing in the file says which), and the second
line says so. Then where, from an ISO 6709 position; the camera, when it
names one; and how long it runs. A clip with neither a date nor a place
says nothing worth asking, and is skipped and counted; so is a file whose
header can't be read.

Captions are another file: a clip's .srt or .vtt beside it is read by
`subtitles`, and its sound, taken out as audio, by `transcripts`.

The contract every file reader shares: FOLDER is walked in sorted order,
skipping hidden files and folders; nothing is written inside FOLDER and no
original is changed; MIRROR inside FOLDER, or FOLDER inside MIRROR, is
refused; the same clip always gives the same bytes. Exit codes, the
kernel's: 0 wrote at least one file; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import struct
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = "usage: videos.py mirror --from FOLDER --to MIRROR"
KINDS = (".mp4", ".mov", ".m4v", ".3gp", ".3g2")
MOOV_MOST = 64 * 1024 * 1024  # a header past this is not one a device wrote
EPOCH = datetime(1904, 1, 1, tzinfo=timezone.utc)  # the format's day one
OLDEST = datetime(1970, 1, 2, tzinfo=timezone.utc)  # before this: a clock unset
STAMP = re.compile(
    r"(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)(?:\.\d+)?"
    r"(Z|[+-]\d\d:?\d\d)?$"
)
ISO6709 = re.compile(r"([+-])(\d+)(\.\d+)?([+-])(\d+)(\.\d+)?")
CONTAINERS = {b"moov", b"udta", b"trak", b"mdia", b"minf"}


class Broken(Exception):
    """The header isn't what the format says: the clip is counted as skipped."""


def boxes(data: bytes, start: int = 0, end: int | None = None):
    """(type, payload start, payload end) for each box in data[start:end]."""
    end = len(data) if end is None else end
    at = start
    while at + 8 <= end:
        size, kind = struct.unpack(">I4s", data[at : at + 8])
        head = 8
        if size == 1:
            if at + 16 > end:
                raise Broken("a large box's size is cut off")
            size = struct.unpack(">Q", data[at + 8 : at + 16])[0]
            head = 16
        elif size == 0:
            size = end - at
        if size < head or at + size > end:
            raise Broken("a box runs past its parent")
        yield kind, at + head, at + size
        at += size


def moov(path: Path) -> bytes:
    """The clip's moov box, read alone: the frames are never read."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        total = f.tell()
        at = 0
        while at + 8 <= total:
            f.seek(at)
            head = f.read(16)
            size, kind = struct.unpack(">I4s", head[:8])
            skip = 8
            if size == 1:
                if len(head) < 16:
                    raise Broken("a large box's size is cut off")
                size, skip = struct.unpack(">Q", head[8:16])[0], 16
            elif size == 0:
                size = total - at
            if size < skip or at + size > total:
                raise Broken("a box runs past the file")
            if kind == b"moov":
                if size > MOOV_MOST:
                    raise Broken("a header too big to be one")
                f.seek(at + skip)
                return f.read(size - skip)
            at += size
    raise Broken("no moov box")


def clock(when: datetime) -> str:
    return when.strftime("%Y-%m-%d %H:%M:%S")


def header_time(data: bytes, a: int, b: int) -> tuple[str, float]:
    """mvhd's creation time (UTC, seconds from 1904) and length in seconds;
    "" for a time that is zero or before 1970, a clock never set."""
    body = data[a:b]
    if body[:1] == b"\x01" and len(body) >= 32:
        made, scale, length = struct.unpack(">Q8xIQ", body[4:32])
    elif body[:1] == b"\x00" and len(body) >= 20:
        made, scale, length = struct.unpack(">I4xII", body[4:20])
    else:
        raise Broken("an mvhd of no known version")
    try:
        at = EPOCH + timedelta(seconds=made)
    except OverflowError:
        at = EPOCH
    seconds = length / scale if scale and length != 0xFFFFFFFF else 0.0
    if length == 0xFFFFFFFFFFFFFFFF:
        seconds = 0.0
    return (clock(at) if at >= OLDEST else ""), seconds


def text_atom(data: bytes, a: int, b: int) -> str:
    """A QuickTime user-data text (©xyz, ©mak): its size, its language, its
    text; or an iTunes-style item holding a data box."""
    if data[a + 4 : a + 8] == b"data":
        for kind, x, y in boxes(data, a, b):
            if kind == b"data":
                return value(data[x:y])
    if b - a < 4:
        return ""
    n = struct.unpack(">H", data[a : a + 2])[0]
    return data[a + 4 : a + 4 + n].decode("utf-8", "replace").strip("\0 ")


def value(body: bytes) -> str:
    """A data box's text: its type (1 is UTF-8) and locale, then the value."""
    if len(body) < 8 or body[1:4] != b"\0\0\x01":
        return ""
    return body[8:].decode("utf-8", "replace").strip("\0 ")


def meta(data: bytes, a: int, b: int) -> dict[str, str]:
    """A meta box's items by name: QuickTime's keys and ilst (a phone's
    com.apple.quicktime.* and com.android.* names), or an MP4's ©-named ones."""
    if data[a + 4 : a + 8] != b"hdlr":  # MP4's meta is a full box: skip it
        a += 4
    keys: list[str] = []
    got: dict[str, str] = {}
    for kind, x, y in boxes(data, a, b):
        if kind == b"keys" and y - x >= 8:
            for _, p, q in boxes(data, x + 8, y):
                keys.append(data[p:q].decode("utf-8", "replace"))
        elif kind == b"ilst":
            for item, p, q in boxes(data, x, y):
                n = struct.unpack(">I", item)[0]
                name = keys[n - 1] if 0 < n <= len(keys) else item.decode("latin-1")
                said = text_atom(data, p, q)
                if said:
                    got.setdefault(name, said)
    return got


def loci(body: bytes) -> str:
    """3GPP's location box (TS 26.244), as an ISO 6709 string: its version,
    language, a name ended by a zero, a role, then longitude, latitude and
    altitude as signed 16.16 fixed point, in that order. "" when cut off."""
    end = body.find(b"\0", 6)
    if end < 0 or len(body) < end + 2 + 12:
        return ""
    lon, lat, _ = struct.unpack(">iii", body[end + 2 : end + 14])
    return f"{lat / 65536:+010.6f}{lon / 65536:+011.6f}/"


def details(data: bytes) -> dict[str, str]:
    """Everything the header names, by item name; mvhd's as 'mvhd' and
    'length'. The first of each name found is kept."""
    got: dict[str, str] = {}

    def walk(a: int, b: int) -> None:
        for kind, x, y in boxes(data, a, b):
            if kind == b"mvhd":
                made, seconds = header_time(data, x, y)
                got.setdefault("mvhd", made)
                got.setdefault("length", f"{seconds:.3f}")
            elif kind == b"meta":
                for k, v in meta(data, x, y).items():
                    got.setdefault(k, v)
            elif kind == b"loci":
                place = loci(data[x:y])
                if place:
                    got.setdefault("loci", place)
            elif kind[:1] == b"\xa9" and kind != b"\xa9too":
                said = text_atom(data, x, y)
                if said:
                    got.setdefault(kind.decode("latin-1"), said)
            elif kind in CONTAINERS:
                walk(x, y)

    walk(0, len(data))
    return got


def dated(got: dict[str, str]) -> tuple[str, str]:
    """(date and time, what clock it is) from a phone's own creation date,
    else the header's."""
    for name in ("com.apple.quicktime.creationdate", "\xa9day"):
        m = STAMP.match(got.get(name, ""))
        if m and m.group(1) != "0000":
            y, mo, d, h, mi, s, zone = m.groups()
            stamp = f"{y}-{mo}-{d} {h}:{mi}:{s}"
            if not zone:
                return stamp, "local time, the camera's clock"
            if zone == "Z":
                return stamp, "time in UTC"
            z = zone.replace(":", "")
            return stamp, f"local time, UTC{z[:3]}:{z[3:]}"
    if got.get("mvhd"):
        return got["mvhd"], "time in UTC, as the header gives it"
    return "", ""


def part(sign: str, whole: str, frac: str | None, width: int) -> float | None:
    """One ISO 6709 coordinate: degrees, or degrees and minutes, or degrees,
    minutes and seconds, by its digits; the fraction is of the last."""
    f = float(frac) if frac else 0.0
    n = len(whole)
    if n == width:
        v = int(whole) + f
    elif n == width + 2:
        v = int(whole[:width]) + (int(whole[width:]) + f) / 60
    elif n == width + 4:
        v = (int(whole[:width]) + int(whole[width : width + 2]) / 60
             + (int(whole[width + 2 :]) + f) / 3600)  # fmt: skip
    else:
        return None
    return -v if sign == "-" else v


def where(raw: str) -> str:
    """'at 48.858400 N, 2.294500 E' from an ISO 6709 position, or ""."""
    m = ISO6709.match(raw.strip())
    if not m:
        return ""
    lat = part(m.group(1), m.group(2), m.group(3), 2)
    lon = part(m.group(4), m.group(5), m.group(6), 3)
    if lat is None or lon is None or not (abs(lat) <= 90 and abs(lon) <= 180):
        return ""
    return (f"at {abs(lat):.6f} {'S' if lat < 0 else 'N'}, "
            f"{abs(lon):.6f} {'W' if lon < 0 else 'E'}")  # fmt: skip


def runs(seconds: float) -> str:
    """'runs 2 min 14 s', or "" for a length of nothing."""
    s = int(round(seconds))
    if s <= 0:
        return ""
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    said = [f"{h} h" if h else "", f"{m} min" if m else "", f"{s} s" if s else ""]
    return "runs " + " ".join(x for x in said if x)


def camera(got: dict[str, str]) -> str:
    make = got.get("com.apple.quicktime.make") or got.get("\xa9mak", "")
    model = got.get("com.apple.quicktime.model") or got.get("\xa9mod", "")
    make, model = " ".join(make.split()), " ".join(model.split())
    if make and model.lower().startswith(make.lower()):
        make = ""  # "GoPro" and "GoPro HERO9": the model says it
    return " ".join(x for x in (make, model) if x)


def passage(path: Path, rel: Path) -> str:
    """The clip's passage, or "" when it has no date and no place; raises
    Broken when its header can't be read."""
    got = details(moov(path))
    stamp, zone = dated(got)
    place = where(
        got.get("com.apple.quicktime.location.ISO6709")
        or got.get("\xa9xyz")
        or got.get("loci", "")
    )
    if not stamp and not place:
        return ""
    cam = camera(got)
    lines = [f"{stamp} {rel.as_posix()}" if stamp else rel.as_posix()]
    lines += [zone, place, f"camera {cam}" if cam else ""]
    lines.append(runs(float(got.get("length") or 0)))
    return "\n".join(x for x in lines if x) + "\n"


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
    """The clips under `folder`, by relative path: hidden folders and files
    skipped, a linked folder never entered, a link out of the folder left out
    and named."""
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if not name.startswith(".") and p.suffix.lower() in KINDS and p.is_file():
                found.append(p)
    found.sort(key=lambda p: p.relative_to(folder).as_posix())
    return [p for p in found if not _goes_out(p, folder)]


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


def inside(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


def mirror(src: Path, dst: Path) -> int:
    if not src.is_dir():
        print(f"refused: not a folder: {src}", file=sys.stderr)
        return kernel.REFUSED
    src, dst = src.resolve(), dst.resolve()
    if inside(dst, src) or inside(src, dst):
        print("refused: MIRROR and FOLDER must not be inside one another",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    wrote = bare = skipped = 0
    for p in _sources(src):
        rel = p.relative_to(src)
        try:
            body = passage(p, rel)
        except (Broken, OSError, struct.error):
            skipped += 1
            continue
        if not body:
            bare += 1
            continue
        write_parts(dst, rel.as_posix(), body)
        wrote += 1
    print(f"wrote {wrote} files to {dst}; {bare} with no date or place; "
          f"skipped {skipped}")  # fmt: skip
    return kernel.ALIVE if wrote else kernel.ESCALATE


def main(argv: list[str]) -> int:
    opts = dict(zip(argv[1::2], argv[2::2])) if argv[:1] == ["mirror"] else {}
    if len(argv) != 5 or sorted(opts) != ["--from", "--to"]:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    return mirror(Path(opts["--from"]), Path(opts["--to"]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
