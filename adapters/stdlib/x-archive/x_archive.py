r"""x_archive.py: An X (Twitter) archive: your posts, replies and direct messages as dated lines. Python 3.9+.

    python adapters/stdlib/x-archive/x_archive.py mirror --from FOLDER --to MIRROR

An X archive keeps its data in .js files: JSON after an assignment, such as
`window.YTD.tweets.part0 = [ ... ]`. This walks FOLDER for .js files of that
shape (hidden folders and files skipped; any other .js, and the archive's other
data files such as likes and followers, skipped and counted) and writes the two
that are your words, oldest first, as dated lines:

    2022-03-02 08:15  Planted out the tomatoes. https://example.org/guide
    2022-03-03 19:40  @ana the slugs are winning. (reply)
    2022-03-04 09:00  dm 12-34: 12: are you coming on Saturday?

A post's text has its entities read (&amp; is &) and each shortened t.co link
replaced by the address it stood for. Times are UTC. A reply is marked. A direct
message line names the conversation and the sender's id (the archive keeps no
names). Retweets are your words only in part and are kept as the archive has
them. Media files and metrics are not copied.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import html
import json
import re
from datetime import datetime, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

WRAPPER = re.compile(
    r"\A\s*window\.YTD\.([A-Za-z0-9_-]+)\.part\d+\s*=\s*(.*?)\s*;?\s*\Z", re.S
)
KINDS = ("tweets", "tweet", "direct-messages", "direct_messages")


def text(v: object) -> str:
    return " ".join(html.unescape(v).split()) if isinstance(v, str) else ""


def tweet_time(v: object) -> str:
    try:
        return (
            datetime.strptime(v, "%a %b %d %H:%M:%S %z %Y")
            .astimezone(timezone.utc)
            .strftime("%Y-%m-%d %H:%M")
        )  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""


def iso_time(v: object) -> str:
    return (
        f"{v[:10]} {v[11:16]}".rstrip()
        if isinstance(v, str) and re.match(r"\d{4}-\d{2}-\d{2}", v)
        else ""
    )


def tweet(t: dict) -> str:
    body = t.get("full_text") if isinstance(t.get("full_text"), str) else t.get("text")
    body = body if isinstance(body, str) else ""
    entities = t.get("entities") if isinstance(t.get("entities"), dict) else {}
    for u in entities.get("urls") if isinstance(entities.get("urls"), list) else []:
        if (
            isinstance(u, dict)
            and isinstance(u.get("url"), str)
            and isinstance(u.get("expanded_url"), str)
        ):
            body = body.replace(u["url"], u["expanded_url"])
    line = text(body)
    return (
        line + (" (reply)" if t.get("in_reply_to_status_id_str") else "")
        if line
        else ""
    )


def convert(data: bytes) -> str | None:
    m = WRAPPER.match(data.decode("utf-8-sig"))
    if not m or m.group(1) not in KINDS:
        return None
    items = json.loads(m.group(2))
    if not isinstance(items, list):
        return None
    rows = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("tweet"), dict):
            t = item["tweet"]
            when, line = tweet_time(t.get("created_at")), tweet(t)
            if line:
                rows.append((when, f"{when}  {line}" if when else line))
        elif isinstance(item.get("dmConversation"), dict):
            conv = item["dmConversation"]
            cid = text(conv.get("conversationId"))
            for msg in (
                conv.get("messages") if isinstance(conv.get("messages"), list) else []
            ):
                mc = msg.get("messageCreate") if isinstance(msg, dict) else None
                if isinstance(mc, dict) and text(mc.get("text")):
                    when = iso_time(mc.get("createdAt"))
                    line = f"dm {cid}: {text(mc.get('senderId'))}: {text(mc['text'])}"
                    rows.append((when, f"{when}  {line}" if when else line))
    return (
        "\n".join(t for _w, t in sorted(rows, key=lambda r: r[0])) + "\n"
        if rows
        else None
    )


EXTS = (".js",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: x_archive.py mirror --from FOLDER --to MIRROR"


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
