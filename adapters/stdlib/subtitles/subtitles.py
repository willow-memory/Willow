"""subtitles.py: subtitle and transcript files, each line cited by its time.

    python adapters/stdlib/subtitles/subtitles.py mirror --from FOLDER --to MIRROR

Walks FOLDER for subtitles and transcripts, skipping hidden folders and
files: .srt files, and .vtt files, which open with WEBVTT. Each cue becomes
one line, its start time first, so what a podcast or a talk said can be
asked about and the answer carries the moment to scrub to:

    00:00:01  The tide keeps its own calendar.
    00:00:04  Ada: And the harbour keeps the tide's.

A cue's lines are joined with a space; styling tags are taken off, and a
WebVTT voice tag becomes the speaker's name with a colon. Times are written
HH:MM:SS, hours added where a cue leaves them off, and the fractions
dropped: a second is as close as a person scrubs. Cue numbers, NOTE and
STYLE blocks say nothing and are left out. A .srt with no readable cue, or
a .vtt without its WEBVTT first line, is skipped and counted, never guessed
at.

Each file is written to MIRROR at the same relative path with .txt added:
`talks/ep1.srt` becomes `MIRROR/talks/ep1.srt.txt`. FOLDER is only read.
Originals are never modified and nothing is written inside it. A file that
cannot be read is skipped and counted, never a crash.

    wrote 2 files to MIRROR; skipped 1

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused
(FOLDER is not a folder, or MIRROR and FOLDER are inside one another).

Point the kernel at MIRROR (`kernel.py init --pile MIRROR ...`) to ask
questions of what was said.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = "usage: subtitles.py mirror --from FOLDER --to MIRROR"
TIME = re.compile(
    r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})[.,](\d{3})\s*-->\s*"
    r"(?:\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{3}"
)
VOICE = re.compile(r"<v(?:\.[^ >]*)?\s+([^>]+)>", re.IGNORECASE)
TAG = re.compile(r"<[^>]*>")


def start_of(line: str) -> str | None:
    """The cue line's start as HH:MM:SS, or None for a line that is no cue
    timing: hours added where left off, the fraction dropped."""
    m = TIME.match(line)
    if not m:
        return None
    h, mnt, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
    return f"{h:02}:{mnt:02}:{s:02}"


def said(lines: list[str]) -> str:
    """A cue's text as one line: joined with a space, a voice tag as its
    speaker's name with a colon, styling tags off."""
    text = " ".join(" ".join(lines).split())
    text = VOICE.sub(lambda m: f"{m.group(1).strip()}: ", text)
    return " ".join(TAG.sub("", text).split())


def cues(raw: bytes, vtt: bool) -> str | None:
    """The mirror text: one line per cue, its start first. None when the file
    is not what its name says (a .vtt without WEBVTT first, a .srt with no
    readable cue)."""
    found = placed(raw, vtt)
    return "\n".join(c for c, _, _ in found) + "\n" if found else None


def placed(raw: bytes, vtt: bool) -> list[tuple[str, int, int]]:
    """Each cue's line, with the file's lines it came from: its timing line
    to its last line of text."""
    lines = raw.decode("utf-8-sig", errors="strict").splitlines()
    if vtt and not (lines and lines[0].strip().split()[:1] == ["WEBVTT"]):
        return []
    out, text, when, skip, at = [], [], None, False, 0
    for n, line in enumerate(lines + [""], 1):
        if not line.strip():
            if when is not None and text:
                out.append((f"{when}  {said(text)}", at, n - 1))
            text, when, skip = [], None, False
            continue
        if skip:
            continue
        if re.match(r"^\s*(NOTE|STYLE|REGION)\b", line) and when is None:
            skip = True
            continue
        got = start_of(line)
        if got:
            when, text, at = got, [], n
        elif when is not None:
            text.append(line)
    return out


def places(found: list[tuple[str, int, int]]) -> dict[str, str]:
    """The mirror contract's places (adapters/stdlib/ci/README.md): each cue's
    mirror line to its lines in the file, so a chunk the kernel cuts from the
    file's one passage is at its own cue."""
    return {str(i): f"lines {a}-{b}" if a != b else f"line {a}"
            for i, (_, a, b) in enumerate(found, 1)}  # fmt: skip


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


# differs on purpose: it reads .srt and .vtt, written out
def _sources(folder: Path) -> list[Path]:
    """The .srt and .vtt files under `folder`, sorted by relative path.
    Hidden folders and files are skipped; symlinked folders not followed."""
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            lower = name.lower()
            if (
                not name.startswith(".")
                and lower.endswith((".srt", ".vtt"))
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


# differs on purpose: cues needs to know a .vtt
def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            found = placed(path.read_bytes(), path.name.lower().endswith(".vtt"))
            if not found:
                skipped += 1
                continue
            text = "\n".join(c for c, _, _ in found) + "\n"
            write_parts(dst, rel.as_posix(), text, places(found))
        except (OSError, UnicodeDecodeError):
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
