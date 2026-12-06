r"""chordpro.py: ChordPro song sheets: titles, lyrics and chords. Python 3.9+.

    python adapters/stdlib/chordpro/chordpro.py mirror --from FOLDER --to MIRROR

Walks FOLDER for ChordPro files (.cho, .chordpro, .chopro, .crd, .pro; hidden
folders and files skipped) and writes each song as its title line, then its
lyrics with the chords taken out of the lines and kept in a line of their own
list, so a question about a lyric finds the song:

    song: Down by the Estuary, by Ada Example (key G, capo 2)
    chords: G, C, D, Em

    Verse:
    Down by the estuary the tide comes in
    Chorus:
    Oh, the water, the water

The directives used: title (t), subtitle (st), artist, composer, lyricist,
album, year, key and capo; `comment` (c) lines are kept as lyrics; verse,
chorus, bridge and tab sections are labelled, and a tab section is dropped.
`#` lines are comments. A chord is a name in square brackets; the chords of a
song are listed once, in the order they first appear. A file may hold several
songs, split by `{new_song}`.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file with no song text is skipped and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

DIRECTIVE = re.compile(r"^\s*\{\s*([A-Za-z_]+)\s*(?::\s*|\s+)?(.*?)\s*\}\s*$")
CHORD = re.compile(r"\[([^\[\]]*)\]")
ALIAS = {"t": "title", "st": "subtitle", "su": "subtitle", "c": "comment", "ci": "comment", "cb": "comment", "ns": "new_song",
         "soc": "start_of_chorus", "eoc": "end_of_chorus", "sov": "start_of_verse", "eov": "end_of_verse", "sob": "start_of_bridge",
         "eob": "end_of_bridge", "sot": "start_of_tab", "eot": "end_of_tab", "k": "key", "a": "artist"}  # fmt: skip
SECTION = {
    "chorus": "Chorus",
    "verse": "Verse",
    "bridge": "Bridge",
    "tab": None,
    "grid": None,
}


def songs(text: str) -> list[dict]:
    """[{meta, chords, lines}] for each song in the file."""
    out: list[dict] = []
    cur = {"meta": {}, "chords": [], "lines": []}
    in_tab = False

    def close() -> None:
        nonlocal cur
        if cur["lines"] or cur["meta"]:
            out.append(cur)
        cur = {"meta": {}, "chords": [], "lines": []}

    for raw in text.replace("\r\n", "\n").split("\n"):
        if raw.lstrip().startswith("#"):
            continue
        m = DIRECTIVE.match(raw)
        if m:
            name = ALIAS.get(m.group(1).lower(), m.group(1).lower())
            arg = m.group(2).strip()
            if name == "new_song":
                close()
            elif name.startswith("start_of_"):
                kind = name[9:]
                in_tab = SECTION.get(kind, "?") is None
                label = SECTION.get(kind, kind.replace("_", " ").title())
                if label and not in_tab:
                    cur["lines"].append(f"{arg or label}:" if arg else f"{label}:")
            elif name.startswith("end_of_"):
                in_tab = False
            elif name == "comment" and arg:
                cur["lines"].append(arg)
            elif (
                name
                in (
                    "title",
                    "subtitle",
                    "artist",
                    "composer",
                    "lyricist",
                    "album",
                    "year",
                    "key",
                    "capo",
                )
                and arg
            ):
                cur["meta"].setdefault(name, arg)
            continue
        if in_tab:
            continue
        for chord in CHORD.findall(raw):
            if chord.strip() and chord.strip() not in cur["chords"]:
                cur["chords"].append(chord.strip())
        lyric = " ".join(CHORD.sub("", raw).split())
        if lyric:
            cur["lines"].append(lyric)
        elif cur["lines"] and cur["lines"][-1] != "":
            cur["lines"].append("")
    close()
    return out


def convert(data: bytes) -> str | None:
    blocks = []
    for s in songs(data.decode("utf-8-sig")):
        meta = s["meta"]
        who = ", ".join(
            x
            for x in (
                f"by {meta['artist']}" if meta.get("artist") else "",
                f"words {meta['lyricist']}" if meta.get("lyricist") else "",
                f"music {meta['composer']}" if meta.get("composer") else "",
            )
            if x
        )
        extra = ", ".join(
            x
            for x in (
                f"key {meta['key']}" if meta.get("key") else "",
                f"capo {meta['capo']}" if meta.get("capo") else "",
                meta.get("year", ""),
            )
            if x
        )
        head = (
            f"song: {meta.get('title', '(untitled)')}"
            + (f", {who}" if who else "")
            + (f" ({extra})" if extra else "")
        )
        lines = [head]
        if meta.get("subtitle"):
            lines.append(meta["subtitle"])
        if meta.get("album"):
            lines.append(f"album: {meta['album']}")
        if s["chords"]:
            lines.append("chords: " + ", ".join(s["chords"]))
        body = "\n".join(s["lines"]).strip("\n")
        blocks.append("\n".join(lines) + ("\n\n" + body if body else ""))
    blocks = [b for b in blocks if b.count("\n") or "(untitled)" not in b]
    return "\n\n".join(blocks) + "\n" if blocks else None


EXTS = (".cho", ".chordpro", ".chopro", ".crd", ".pro")
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: chordpro.py mirror --from FOLDER --to MIRROR"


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
