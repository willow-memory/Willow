r"""meta_archive.py: Facebook and Instagram's Download Your Information files: posts, comments and messages. Python 3.9+.

    python adapters/stdlib/meta-archive/meta_archive.py mirror --from FOLDER --to MIRROR

Walks FOLDER for the JSON files of a Download Your Information export (hidden
folders and files skipped; any other JSON skipped and counted) and writes the
three kinds that are your words, oldest first, as dated lines:

    2024-03-02 08:15  Garden chat (Ana, Ben)  Ana: Six hours of sun.
    2024-03-02 09:00  post: Planted out the tomatoes.
    2024-03-03 19:40  comment: The slugs are winning.

Messages (message_1.json: an object with `participants` and `messages`) are
written with the conversation's title, or its participants if it has none, and
who sent each one. Posts (your_posts_1.json: a list with `timestamp` and
`data[].post`) and comments (an object with a list of `timestamp` and
`data[].comment.comment`) are written as "post" and "comment". The export writes
its text as UTF-8 read as Latin-1, so an accented letter arrives garbled
("Ã©" for "é"); that is undone where it can be. Times are UTC. Photos, videos,
reactions and the other fields are not copied.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import json
from datetime import datetime, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402


def fix(s: object) -> str:
    """Text as the export garbles it (UTF-8 read as Latin-1), put right when it can be."""
    if not isinstance(s, str):
        return ""
    try:
        s = s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return " ".join(s.split())


def when(ts: object, ms: bool = False) -> str:
    if isinstance(ts, bool) or not isinstance(ts, (int, float)):
        return ""
    try:
        return datetime.fromtimestamp(
            ts / (1000 if ms else 1), tz=timezone.utc
        ).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):
        return ""


def messages(doc: dict) -> list[tuple[str, str]]:
    names = (
        [
            fix(p.get("name"))
            for p in doc.get("participants", [])
            if isinstance(p, dict) and fix(p.get("name"))
        ]
        if isinstance(doc.get("participants"), list)
        else []
    )
    title = fix(doc.get("title")) or ", ".join(names)
    label = (
        f"{title} ({', '.join(names)})"
        if title and names and title not in names and ", ".join(names) != title
        else title
    )
    rows = []
    for m in doc["messages"]:
        if isinstance(m, dict) and fix(m.get("content")):
            stamp = when(m.get("timestamp_ms"), ms=True)
            line = f"{label}  {fix(m.get('sender_name')) or '(unknown)'}: {fix(m['content'])}".strip()
            rows.append((stamp, f"{stamp}  {line}" if stamp else line))
    return rows


def entries(items: list, kind: str) -> list[tuple[str, str]]:
    rows = []
    for i in items:
        if not isinstance(i, dict):
            continue
        for d in i.get("data", []) if isinstance(i.get("data"), list) else []:
            if not isinstance(d, dict):
                continue
            inner = d.get("comment")
            body = (
                fix(inner.get("comment"))
                if isinstance(inner, dict) and kind == "comment"
                else fix(d.get("post"))
                if kind == "post"
                else ""
            )
            if body:
                stamp = when(i.get("timestamp"))
                rows.append(
                    (stamp, f"{stamp}  {kind}: {body}" if stamp else f"{kind}: {body}")
                )
    return rows


def convert(data: bytes) -> str | None:
    doc = json.loads(data.decode("utf-8-sig"))
    rows: list[tuple[str, str]] = []
    if (
        isinstance(doc, dict)
        and isinstance(doc.get("messages"), list)
        and isinstance(doc.get("participants"), list)
    ):
        rows = messages(doc)
    elif isinstance(doc, list) and any(
        isinstance(i, dict) and "timestamp" in i and "data" in i for i in doc
    ):
        rows = entries(doc, "post")
    elif isinstance(doc, dict):
        for key, value in doc.items():
            if key.startswith("comments") and isinstance(value, list):
                rows += entries(value, "comment")
    return (
        "\n".join(t for _s, t in sorted(rows, key=lambda r: r[0])) + "\n"
        if rows
        else None
    )


EXTS = (".json",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: meta_archive.py mirror --from FOLDER --to MIRROR"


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
