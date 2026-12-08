r"""logs.py: System and app logs (syslog, journald's export, nginx): each line dated. Python 3.9+.

    python adapters/stdlib/logs/logs.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .log files that are one of four kinds of log (hidden folders
and files skipped; any other .log skipped and counted) and writes each entry as a
dated line, so you can ask when something started:

    2024-03-02 08:15  host sshd: Accepted publickey for ana from 10.0.0.2
    Mar 02 08:16  host cron: (root) CMD (run-parts /etc/cron.hourly)
    2024-03-02 08:17  192.0.2.7 GET /garden 200 1234

Syslog (`Mar  2 08:15:30 host sshd[1234]: message`, or the ISO form rsyslog writes,
`2024-03-02T08:15:30+00:00 host sshd[1234]: message`), journald's export format
(`journalctl -o export`: KEY=value blocks with `__REALTIME_TIMESTAMP`, `MESSAGE`
and `SYSLOG_IDENTIFIER`), the web servers' access log (nginx and Apache's
combined format), and an application's own log: an ISO time, then its level
(`2026-02-27T08:03:10Z ERROR build 813 failed`, `2026-02-27 08:03:10,412
[WARN] disk low`, the level kept, the seconds taken off). A classic syslog line has no year, and none is invented: it
keeps its month and day as written. Process ids are taken off. Lines that are not
entries (a stack trace under an error) are left out. A file is a log of one of the
kinds when most of its first twenty lines are; one over 50 MB is not read.

Each file is written to MIRROR at the same relative path with `.txt` added.
A mirror bigger than the kernel reads from one file (`kernel.MAX_FILE`, 1 MB)
is cut between entries into parts it can: `NAME.txt`, then `NAME.part2.txt`
and on, so a busy day's journal is still asked of rather than silently left
out. Parts a shorter earlier run left behind are removed. FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

BIGGEST = 50 * 1024 * 1024
SYSLOG = re.compile(
    r"^(?P<mon>[A-Z][a-z]{2}) {1,2}(?P<day>\d{1,2}) (?P<hm>\d{2}:\d{2}):\d{2} (?P<host>\S+) (?P<proc>[^\s:\[]+)(?:\[\d+\])?: ?(?P<msg>.*)$"
)
ISO = re.compile(
    r"^(?P<d>\d{4}-\d{2}-\d{2})[T ](?P<hm>\d{2}:\d{2})[\d:.]*(?:Z|[+-]\d{2}:?\d{2})? (?P<host>\S+) (?P<proc>[^\s:\[]+)(?:\[\d+\])?: ?(?P<msg>.*)$"
)
LEVELS = (
    "TRACE|DEBUG|INFO|NOTICE|WARN|WARNING|ERROR|ERR|CRITICAL|CRIT|FATAL|ALERT|EMERG"
)
APP = re.compile(
    rf"^(?P<d>\d{{4}}-\d{{2}}-\d{{2}})[T ](?P<hm>\d{{2}}:\d{{2}})[\d:.,]*(?:Z|[+-]\d{{2}}:?\d{{2}})? \[?(?P<level>{LEVELS})\]?:? (?P<msg>.*)$"
)
ACCESS = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<d>\d{2})/(?P<mon>[A-Z][a-z]{2})/(?P<y>\d{4}):(?P<hm>\d{2}:\d{2}):\d{2} [^\]]*\] "(?P<req>[^"]*)" (?P<status>\d{3}) (?P<size>\S+)'
)
MONTHS = {
    m: i
    for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)
}


def entry(line: str) -> str:
    """A log line as a dated line, or "" when it is not an entry of a known kind."""
    if m := APP.match(line):
        return f"{m['d']} {m['hm']}  {m['level']} {m['msg'].strip()}".rstrip()
    if m := ISO.match(line):
        return (
            f"{m['d']} {m['hm']}  {m['host']} {m['proc']}: {m['msg'].strip()}".rstrip(
                ": "
            )
        )
    if m := SYSLOG.match(line):
        if m["mon"] in MONTHS:
            return f"{m['mon']} {int(m['day']):02d} {m['hm']}  {m['host']} {m['proc']}: {m['msg'].strip()}".rstrip(
                ": "
            )
    if m := ACCESS.match(line):
        if m["mon"] in MONTHS:
            parts = m["req"].split()
            what = " ".join(parts[:2]) if len(parts) >= 2 else m["req"]
            return f"{m['y']}-{MONTHS[m['mon']]:02d}-{m['d']} {m['hm']}  {m['ip']} {what} {m['status']} {m['size']}"
    return ""


def journal(text: str) -> list[str]:
    out = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        fields = dict(
            ln.split("=", 1)
            for ln in block.split("\n")
            if "=" in ln and ln.split("=", 1)[0].isupper()
        )
        stamp, msg = (
            fields.get("__REALTIME_TIMESTAMP", ""),
            fields.get("MESSAGE", "").strip(),
        )
        if stamp.isdigit() and msg:
            try:
                when = datetime.fromtimestamp(
                    int(stamp) / 1_000_000, tz=timezone.utc
                ).strftime("%Y-%m-%d %H:%M")
            except (OverflowError, OSError, ValueError):
                continue
            who = " ".join(
                x
                for x in (
                    fields.get("_HOSTNAME", ""),
                    fields.get("SYSLOG_IDENTIFIER", ""),
                )
                if x
            )
            out.append(f"{when}  {who}: {msg}" if who else f"{when}  {msg}")
    return out


def convert(data: bytes) -> str | None:
    if len(data) > BIGGEST:
        raise ValueError("a log over 50 MB is not read")
    text = data.decode("utf-8-sig", errors="replace")
    head = [ln for ln in text.split("\n") if ln.strip()][:20]
    if "__REALTIME_TIMESTAMP=" in text[:5000]:
        found = journal(text)
    else:
        lines = [entry(ln.rstrip()) for ln in text.split("\n")]
        if not head or sum(1 for ln in head if entry(ln.rstrip())) * 2 < len(head):
            return None
        found = [x for x in lines if x]
    return "\n".join(found) + "\n" if found else None


EXTS = (".log",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: logs.py mirror --from FOLDER --to MIRROR"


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


# differs on purpose: a long log is written in parts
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
