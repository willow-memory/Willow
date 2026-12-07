r"""takeout.py: Google Takeout's My Activity and YouTube history as dated lines. Python 3.9+.

    python adapters/stdlib/takeout/takeout.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .json and .html files that are a My Activity export (hidden
folders and files skipped; any other JSON or HTML skipped and counted) and
writes each activity as one dated line, in the file's own order:

    2024-03-03 10:15 Searched for leek soup

    2024-03-02 19:40 Watched Leek and potato soup (Soup Kitchen)

Takeout writes the same shape for every product: `My Activity/<Product>/
MyActivity.json` (or `.html`), and YouTube's `history/watch-history` and
`search-history`, as JSON or HTML. A JSON file is a list of activities, each
with a `header` (the product), a `title` ("Searched for ..."), a `time` and
`subtitles` (a watch's channel); an HTML file is the same in `outer-cell`
blocks, a `content-cell` holding the title, the channel and the date. A file
is told by what it holds, not by its name.

The time is the file's: a JSON `time` is in UTC, written to the minute. An
HTML date is written in the account's own time zone and language; an English
one ("Mar 3, 2024, 10:15:22 AM GMT", or "3 Mar 2024, 10:15:22 GMT") is
written to the minute as it reads, the clock of the zone it names. When any
zone is other than GMT or UTC, the zones the file uses are named once, in a
passage of its own at the top ("time zone: CET, CEST"), not on every line, so
a line's time is the local one and which of those zones it was in is not
said beside it. A date in another language, or one that doesn't read in full,
is kept as written in brackets ("[3 mars 2024, 10:15:22 UTC]"), never guessed.

Only what the file says is written: the title as Google wrote it, then its
subtitles (a watch's channel) in brackets and its details ("From Google Ads")
in square brackets. Nothing is added to every line: no product name (the
file's path holds it), no labels, and nothing for a part that is missing: an
activity with no date starts with its title, one with no title is its date,
and one with neither is left out. Links, `products`, `activityControls` and
places (`locationInfos`) are not copied.

Each activity is its own passage, with a blank line between: the kernel
serves a passage that holds half of a question's words, so "when did I
search for leek soup" is answered by the one line that holds the search and
its date, never by a run of other searches that happens to hold "soup". A
word written into every passage would be half of any two-word question, and
would serve an unrelated activity for something the export doesn't hold.

Each file is written to MIRROR at the same relative path with `.txt` added.
A mirror bigger than the kernel reads from one file (`kernel.MAX_FILE`, 1 MB),
as years of YouTube history are, is cut between activities into parts it can:
`NAME.txt`, then `NAME.part2.txt` and on. Parts a shorter earlier run left
behind are removed. FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

MONTHS = {
    m: i
    for i, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ),
        1,
    )
    for m in names
}
ZONE = r"(?P<zone>[A-Z]{2,5}(?:[+-]\d{1,2}(?::\d{2})?)?)"
CLOCK = r"(?P<h>\d{1,2}):(?P<mi>\d{2})(?::\d{2})?"
#: "Mar 3, 2024, 10:15:22 AM GMT" (US English) and
#: "3 Mar 2024, 10:15:22 GMT" (British English)
US = re.compile(
    rf"(?P<mon>[A-Za-z]+)\.? (?P<d>\d{{1,2}}), (?P<y>\d{{4}}),? {CLOCK} ?(?P<ap>[AaPp]\.?[Mm]\.?) {ZONE}"
)
GB = re.compile(
    rf"(?P<d>\d{{1,2}}) (?P<mon>[A-Za-z]+)\.? (?P<y>\d{{4}}),? {CLOCK} {ZONE}"
)
ISO = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]00:?00)"
)


def clean(text: object) -> str:
    """A text with its runs of whitespace (no-break and thin spaces too) made one space."""
    return " ".join(text.split()) if isinstance(text, str) else ""


def stamp(y: int, mo: int, d: int, h: int, mi: int) -> str | None:
    try:
        return datetime(y, mo, d, h, mi).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return None


def json_when(raw: object) -> str:
    """A JSON `time` as "YYYY-MM-DD HH:MM" (UTC), else as written, or "" for none."""
    text = clean(raw)
    if not text:
        return ""
    m = ISO.fullmatch(text)
    got = m and stamp(*(int(g) for g in m.groups()))
    return got or f"[{text}]"


def html_when(raw: str) -> tuple[str, str]:
    """An HTML date line to the minute and its zone as written, else as
    written in brackets with no zone."""
    text = clean(raw)
    m = US.fullmatch(text) or GB.fullmatch(text)
    mo = m and MONTHS.get(m.group("mon").lower())
    if not m or not mo:
        return f"[{text}]", ""
    h = int(m.group("h"))
    if "ap" in m.groupdict():
        if not 1 <= h <= 12:
            return f"[{text}]", ""
        h = h % 12 + (12 if m.group("ap")[0] in "Pp" else 0)
    got = stamp(int(m.group("y")), mo, int(m.group("d")), h, int(m.group("mi")))
    if not got:
        return f"[{text}]", ""
    return got, m.group("zone")


def line(when: str, title: str, subs: list[str], details: list[str]) -> str:
    """One activity: its time, its title, its subtitles and details, each only
    when the file has it ("" when it has none)."""
    out = [when, title]
    if subs:
        out.append("(" + "; ".join(subs) + ")")
    if details:
        out.append("[" + "; ".join(details) + "]")
    return " ".join(t for t in out if t)


def from_json(data: bytes) -> list[str] | None:
    """A My Activity JSON file's lines, or None when it isn't one."""
    try:
        items = json.loads(data.decode("utf-8-sig"))
    except ValueError:
        return None
    if not isinstance(items, list) or not items:
        return None
    if not all(
        isinstance(it, dict) and "header" in it and "title" in it for it in items
    ):
        return None
    out = []
    for it in items:
        names = []
        for key in ("subtitles", "details"):
            got = it.get(key) if isinstance(it.get(key), list) else []
            names.append(
                [n for s in got if isinstance(s, dict) and (n := clean(s.get("name")))]
            )
        got = line(json_when(it.get("time")), clean(it.get("title")), *names)
        if got:
            out.append(got)
    return out or None


class Cells(HTMLParser):
    """The `outer-cell` blocks of a My Activity page: for each, its body's
    lines (split at <br>) and its caption's lines, a bold label as "\x00label"."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cells: list[dict] = []
        self.stack: list[str | None] = []  # each open div's part, or None

    def part(self) -> str | None:
        return next((p for p in reversed(self.stack) if p), None)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "div":
            cls = (dict(attrs).get("class") or "").split()
            role = None
            if "outer-cell" in cls:
                self.cells.append({"body": "", "caption": ""})
                role = "outer"
            elif self.cells and "content-cell" in cls:
                if "mdl-typography--caption" in cls:
                    role = "caption"
                elif "mdl-typography--text-right" not in cls:
                    role = "body"
            self.stack.append(role)
        elif tag == "br" and self.part() in ("body", "caption"):
            self.cells[-1][self.part()] += "\n"
        elif tag == "b" and self.part() == "caption":
            self.cells[-1]["caption"] += "\n\x00"

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self.stack:
            self.stack.pop()
        elif tag == "b" and self.part() == "caption":
            self.cells[-1]["caption"] += "\n"

    def handle_data(self, data: str) -> None:
        if self.part() in ("body", "caption"):  # a line ends only at <br>
            self.cells[-1][self.part()] += data.replace("\n", " ").replace("\r", " ")


def lines_of(text: str) -> list[str]:
    return [t for t in (clean(x) for x in text.split("\n")) if t and t != "\x00"]


def from_html(data: bytes) -> list[str] | None:
    """A My Activity HTML page's lines, or None when it isn't one."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    if "outer-cell" not in text or "content-cell" not in text:
        return None
    page = Cells()
    page.feed(text)
    page.close()
    out, zones = [], []
    for cell in page.cells:
        body = lines_of(cell["body"])
        if not body:
            continue
        title, *rest = body
        when, zone = html_when(rest.pop()) if rest else ("", "")
        if zone and zone not in zones:
            zones.append(zone)
        details, label = [], ""
        for t in lines_of(cell["caption"]):
            if t.startswith("\x00"):
                label = t[1:].strip().rstrip(":")
            elif label == "Details":
                details.append(t)
        out.append(line(when, title, rest, details))
    if out and set(zones) - {"GMT", "UTC"}:
        out.insert(0, "time zone: " + ", ".join(zones))
    return out or None


def convert(data: bytes, name: str) -> str | None:
    """The mirror of one file, each activity a passage, or None when it isn't one."""
    got = from_json(data) if name.lower().endswith(".json") else from_html(data)
    return "\n\n".join(got) + "\n" if got else None


EXTS = (".json", ".html", ".htm")
ERRORS = (OSError, UnicodeDecodeError, ValueError, RecursionError)

USAGE = "usage: takeout.py mirror --from FOLDER --to MIRROR"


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


# differs on purpose: convert needs the file's name, for which export it is
def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = convert(path.read_bytes(), path.name)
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
