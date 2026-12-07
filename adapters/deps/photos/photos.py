"""photos.py: when and where each photo was taken, as dated lines in a mirror.

    python adapters/deps/photos/photos.py mirror --from FOLDER --to MIRROR

Needs Pillow (MIT-CMU), pinned in requirements.txt beside this file:

    pip install -r adapters/deps/photos/requirements.txt

For each photo under FOLDER (.jpg, .jpeg, .tif, .tiff, .png, .webp) it reads
the EXIF a camera or phone wrote into it and writes `MIRROR/<same relative
path>.txt`, one passage:

    2024-07-14 09:32:10 holidays/eiffel.jpg
    at 48.858370 N, 2.294480 E
    camera Apple iPhone 12

the first line its date and time as the camera wrote them (no time zone is
guessed), then where, when it has GPS, then the camera, when it names one.
A photo with neither a date nor a place says nothing worth asking, and is
skipped and counted; so is a file Pillow can't open.

The contract every file reader shares: FOLDER is walked in sorted order,
skipping hidden files and folders; nothing is written inside FOLDER and no
original is changed; MIRROR inside FOLDER, or FOLDER inside MIRROR, is
refused; the same photo always gives the same bytes.

If Pillow isn't installed it refuses and names the install; it never skips
quietly. Exit codes, the kernel's: 0 wrote at least one file; 42 nothing
readable; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

INSTALL = "pip install -r adapters/deps/photos/requirements.txt"
KINDS = (".jpg", ".jpeg", ".tif", ".tiff", ".png", ".webp")
EXIF, GPS = 0x8769, 0x8825  # the EXIF and GPS sub-directories
MAKE, MODEL, STAMP, TAKEN = 0x010F, 0x0110, 0x0132, 0x9003
STAMP_FORM = re.compile(r"(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d):(\d\d)")


def when(raw) -> str:
    """'YYYY-MM-DD HH:MM:SS' from EXIF's 'YYYY:MM:DD HH:MM:SS', or ""; a
    camera with no clock set writes zeros, which is no date."""
    m = STAMP_FORM.fullmatch(str(raw or "").strip("\0 "))
    if not m or m.group(1) == "0000":
        return ""
    y, mo, d, h, mi, s = m.groups()
    return f"{y}-{mo}-{d} {h}:{mi}:{s}"


def degrees(dms, ref) -> float | None:
    """Degrees from EXIF's (degrees, minutes, seconds), south and west below
    zero; None when it isn't three numbers."""
    try:
        d, m, s = (float(x) for x in dms)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    value = d + m / 60 + s / 3600
    return -value if str(ref).strip("\0 ").upper() in ("S", "W") else value


def where(gps) -> str:
    """'at 48.858370 N, 2.294480 E', or "" with no usable position."""
    lat, lon = degrees(gps.get(2), gps.get(1)), degrees(gps.get(4), gps.get(3))
    if lat is None or lon is None or not (abs(lat) <= 90 and abs(lon) <= 180):
        return ""
    return (f"at {abs(lat):.6f} {'S' if lat < 0 else 'N'}, "
            f"{abs(lon):.6f} {'W' if lon < 0 else 'E'}")  # fmt: skip


def text(s) -> str:
    return " ".join(str(s or "").replace("\0", " ").split())


def passage(path: Path, rel: Path) -> str:
    """The photo's passage, or "" when it has no date and no place; raises
    when Pillow can't open it."""
    from PIL import Image

    with warnings.catch_warnings():  # a damaged file is counted, not shouted
        warnings.simplefilter("ignore")
        with Image.open(path) as im:
            exif = im.getexif()
    sub = exif.get_ifd(EXIF)
    stamp = when(sub.get(TAKEN)) or when(exif.get(STAMP))
    place = where(exif.get_ifd(GPS))
    if not stamp and not place:
        return ""
    make, model = text(exif.get(MAKE)), text(exif.get(MODEL))
    if make and model.lower().startswith(make.lower()):
        make = ""  # "Canon" and "Canon EOS 5D": the model says it
    camera = " ".join(x for x in (make, model) if x)
    lines = [f"{stamp} {rel.as_posix()}" if stamp else rel.as_posix()]
    lines += [x for x in (place, f"camera {camera}" if camera else "") if x]
    return "\n".join(lines) + "\n"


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
        import PIL  # noqa: F401
    except ImportError:
        print(f"refused: photos needs Pillow: {INSTALL}", file=sys.stderr)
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
    wrote = bare = skipped = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in KINDS:
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if _goes_out(p, src):
            skipped += 1
            continue
        try:
            body = passage(p, rel)
        except Exception:  # Pillow raises many kinds for a damaged file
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
