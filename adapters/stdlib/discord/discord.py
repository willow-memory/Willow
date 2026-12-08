r"""discord.py: Discord's data package: your messages, one dated line each, by server and channel. Python 3.9+.

    python adapters/stdlib/discord/discord.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .zip files that are a Discord data package (a zip holding
`messages/c<id>/messages.json` or `messages.csv` for each channel; hidden
folders and files skipped; any other zip skipped and counted) and writes the
messages you sent, oldest first, as dated lines:

    2024-03-02 08:15  Garden Club #garden  Six hours of sun.
    2024-03-02 08:16  Direct Message with ben  See you Saturday.

The package is read as the zip it is, without unpacking it to disk. The channel
is named from its `channel.json` (the server, then #channel) or, for a direct
message, from the package's `messages/index.json`; one with neither is "channel"
and its id. Both the older JSON and the newer CSV message files are read. A
message with no text (an attachment alone) is written as "[attachment]". The
package holds only your own messages, so there is no author on a line. Times are
as the package gives them (UTC). A member over 5 MB is left out.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import csv
import io
import json
import re
import zipfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

BIGGEST = 5 * 1024 * 1024
MEMBERS = 20_000
MESSAGES = re.compile(r"^(?:.*/)?messages/(c?\d+)/messages\.(json|csv)$", re.I)


def text(v: object) -> str:
    return " ".join(v.split()) if isinstance(v, str) else ""


def stamp(v: object) -> str:
    s = text(v)
    return f"{s[:10]} {s[11:16]}".rstrip() if re.match(r"\d{4}-\d{2}-\d{2}", s) else ""


def channel_name(info: dict | None, listed: str, cid: str) -> str:
    if isinstance(info, dict):
        guild = info.get("guild") if isinstance(info.get("guild"), dict) else {}
        if text(info.get("name")):
            return " ".join(
                x for x in (text(guild.get("name")), "#" + text(info["name"])) if x
            )
    return listed or f"channel {cid.lstrip('c')}"


def convert(data: bytes) -> str | None:
    rows = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        if len(infos) > MEMBERS:
            return None
        found = [
            (i, m)
            for i in infos
            if (m := MESSAGES.match(i.filename)) and i.file_size <= BIGGEST
        ]
        if not found:
            return None
        names = {i.filename.lower(): i for i in infos}
        index = {}
        for key, i in names.items():
            if key.endswith("messages/index.json") and i.file_size <= BIGGEST:
                loaded = json.loads(z.read(i).decode("utf-8-sig"))
                index = (
                    {str(k): text(v) for k, v in loaded.items()}
                    if isinstance(loaded, dict)
                    else {}
                )
        for info, m in found:
            cid, kind = m.group(1), m.group(2).lower()
            folder = info.filename[: info.filename.rfind("/") + 1]
            meta_info = names.get((folder + "channel.json").lower())
            meta = (
                json.loads(z.read(meta_info).decode("utf-8-sig"))
                if meta_info and meta_info.file_size <= BIGGEST
                else None
            )
            label = channel_name(meta, index.get(cid.lstrip("c"), ""), cid)
            body = z.read(info).decode("utf-8-sig")
            if kind == "json":
                loaded = json.loads(body)
                items = (
                    [
                        (i.get("Timestamp"), i.get("Contents"), i.get("Attachments"))
                        for i in loaded
                        if isinstance(i, dict)
                    ]
                    if isinstance(loaded, list)
                    else []
                )
            else:
                items = [
                    (r.get("Timestamp"), r.get("Contents"), r.get("Attachments"))
                    for r in csv.DictReader(io.StringIO(body))
                ]
            for ts, contents, attachments in items:
                said = text(contents) or ("[attachment]" if text(attachments) else "")
                if said:
                    when = stamp(ts)
                    rows.append(
                        (
                            when,
                            f"{when}  {label}  {said}" if when else f"{label}  {said}",
                        )
                    )
    return (
        "\n".join(t for _s, t in sorted(rows, key=lambda r: r[0])) + "\n"
        if rows
        else None
    )


EXTS = (".zip",)
ERRORS = (
    OSError,
    UnicodeDecodeError,
    ValueError,
    zipfile.BadZipFile,
    RuntimeError,
    csv.Error,
)

USAGE = "usage: discord.py mirror --from FOLDER --to MIRROR"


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
