"""webarchive.py: pages Safari saved as .webarchive, as their readable text,
with the address they came from, read the way web-pages reads a saved page.

    python adapters/stdlib/webarchive/webarchive.py mirror --from FOLDER --to MIRROR

A .webarchive is a property list: the page's own bytes, its address and its
charset under `WebMainResource`, each frame of it as an archive of the same
shape under `WebSubframeArchives`, and its pictures, styles and scripts
under `WebSubresources`. This writes, for each .webarchive under FOLDER,
`MIRROR/<same relative path>.txt`: what web-pages writes for the same page
(its address, then its blocks, the title first, one paragraph each), then
each frame's blocks under the frame's own address, alone on its line.

A page is read in the charset the archive names for it, else the one its
own `<meta charset>` names, else as UTF-8 with what isn't replaced. A file
that isn't a web archive, or whose page isn't HTML or plain text (a saved
PDF or picture), is skipped and counted. The contract every reader shares:
hidden files and folders are skipped; nothing is written inside FOLDER; the
same folder gives the same bytes. Exit codes: 0 wrote at least one file, 42
nothing to read, 2 refused.
"""

from __future__ import annotations

import json
import codecs
import plistlib
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[1] / "web-pages"))
import kernel  # noqa: E402
import web_pages  # noqa: E402

READS = (".webarchive",)
TEXT = ("text/html", "text/plain")


def inside(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


def decode(raw: bytes, named: str) -> str:
    """A resource's text: in the charset the archive names, else the one the
    page's meta tag names, else UTF-8 with what isn't replaced."""
    for name in (named, *_meta(raw)):
        try:
            return raw.decode(codecs.lookup(name).name)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _meta(raw: bytes) -> list[str]:
    m = web_pages.CHARSET.search(raw[:4096])
    return [m.group(1).decode("ascii")] if m else []


def resource(archive: object) -> tuple[str, str, str] | None:
    """An archive's main resource as (MIME type, address, text), or None
    when it isn't one: no WebMainResource, or no bytes in it."""
    main = archive.get("WebMainResource") if isinstance(archive, dict) else None
    if not isinstance(main, dict) or not isinstance(main.get("WebResourceData"), bytes):
        return None
    mime = str(main.get("WebResourceMIMEType", "")).strip().lower()
    url = str(main.get("WebResourceURL", "")).strip()
    named = str(main.get("WebResourceTextEncodingName", "")).strip()
    return mime, url, decode(main["WebResourceData"], named)


def blocks(mime: str, text: str) -> list[str]:
    """A page's blocks as web-pages reads them; plain text by its blank lines,
    each line kept, so a list stays a list."""
    if mime == "text/plain":
        paras = re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n").replace("\r", "\n"))
        lines = [
            [" ".join(x.split()) for x in p.split("\n") if x.strip()] for p in paras
        ]
        return ["\n".join(p) for p in lines if p]
    return web_pages.as_text(text).split("\n\n")[1:]


def frames(archive: dict) -> list[str]:
    """Every frame's text under the main page, in the order the archive keeps
    them, a frame's own frames after it, each under its own address alone on
    its line (no label: a word written above every frame would answer any
    question holding it); one that isn't text gives its type instead."""
    out = []
    subs = archive.get("WebSubframeArchives")
    for sub in subs if isinstance(subs, list) else []:
        got = resource(sub)
        if got is None:
            continue
        mime, url, text = got
        if mime in TEXT:
            out += [url, *(b.strip() for b in blocks(mime, text))]
        else:
            out.append(f"{url} ({mime or '?'})".strip())
        out += frames(sub)
    return [s for s in out if s]


def as_text(raw: bytes) -> str | None:
    """A .webarchive's page as web-pages would write it, then its frames; None
    when it isn't a web archive or its page isn't HTML or plain text."""
    try:
        archive = plistlib.loads(raw)
    except Exception:  # plistlib raises several kinds on a broken file
        return None
    got = resource(archive)
    if got is None or got[0] not in TEXT:
        return None
    mime, url, text = got
    if mime == "text/html":
        page = web_pages.as_text(text, url).rstrip("\n").split("\n\n")
    else:
        page = [f"address: {url or 'not in the file'}", *blocks(mime, text)]
    return "\n\n".join([*page, *frames(archive)]) + "\n"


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
    src, dst = src.resolve(), dst.resolve()
    if not src.is_dir():
        print(f"refused: {src} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    if inside(dst, src) or inside(src, dst):
        print("refused: the mirror and the folder can't be inside each other",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    wrote = skipped = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in READS:
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if _goes_out(p, src):
            skipped += 1
            continue
        text = as_text(p.read_bytes())
        if text is None:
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
    raise SystemExit(main(sys.argv[1:]))
