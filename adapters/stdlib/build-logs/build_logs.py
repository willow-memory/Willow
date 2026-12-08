r"""build_logs.py: CI run logs you downloaded: each failing step as a passage. Python 3.9+.

    python adapters/stdlib/build-logs/build_logs.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .log and .txt files that are a CI run log (hidden folders and
files skipped; any other file skipped and counted) and writes each step that
failed as a short passage: the step's name, the time of its error, the last
lines it printed and the error itself:

    failed step: Run pytest (2026-10-29 03:28)
      FAILED tests/test_garden.py::test_sun - assert 5 == 6
      ===== 1 failed, 40 passed in 2.31s =====
      ##[error]Process completed with exit code 1.

Three logs are read, told apart by their lines: GitHub Actions and Forgejo
Actions (a timestamp on every line, `##[group]` steps, `##[error]` lines), the
same as `gh run view --log-failed` prints it (a job name, a step name and a
timestamp, separated by tabs), and GitLab CI (`section_start:` markers and
`ERROR:` lines). A step keeps its last 15 lines before the error. A log with no
failing step is skipped and counted: a run that passed has nothing to find.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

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

KEEP = 15  # lines of a failing step shown before its error
STAMP = re.compile(
    r"^((?:[^\t\n]*\t){0,2})(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})[\d:.]*Z ?(.*)$"
)
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
SECTION = re.compile(r"section_(start|end):\d+:([\w.\-]+)")


def github(lines: list[str]) -> list[str]:
    out: list[str] = []
    step, body = "(job)", []
    for raw in lines:
        m = STAMP.match(raw)
        if not m:
            continue
        prefix, day, hm, text = m.groups()
        fields = prefix.split("\t")
        if len(fields) >= 3 and fields[1].strip():
            step = fields[
                1
            ].strip()  # gh run view --log-failed names the step on every line
        text = ANSI.sub("", text).rstrip()
        if text.startswith("##[group]"):
            step, body = text[len("##[group]") :].strip() or step, []
        elif text.startswith("##[endgroup]"):
            body = []
        elif text.startswith("##[error]"):
            tail = body[-KEEP:] + [text]
            out.append(
                f"failed step: {step} ({day} {hm})\n"
                + "\n".join("  " + t for t in tail)
            )
            body = []
        else:
            body.append(text)
    return out


def gitlab(lines: list[str]) -> list[str]:
    out, name, body = [], "(job)", []
    for raw in lines:
        text = ANSI.sub("", raw.replace("\r", "\n")).rstrip()
        for part in text.split("\n"):
            m = SECTION.search(part)
            if m:
                if m.group(1) == "start":
                    name, body = m.group(2), []
                continue
            clean = part.strip()
            if clean.startswith("ERROR:") and "Job failed" in clean:
                out.append(
                    f"failed step: {name}\n"
                    + "\n".join("  " + t for t in (body[-KEEP:] + [clean]))
                )
                body = []
            elif clean:
                body.append(clean)
    return out


def convert(data: bytes) -> str | None:
    text = data.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    lines = text.split("\n")
    if sum(1 for ln in lines[:200] if STAMP.match(ln)) >= 2:
        found = github(lines)
    elif "section_start:" in text or "Running with gitlab-runner" in text:
        found = gitlab(lines)
    else:
        return None
    return "\n\n".join(found) + "\n" if found else None


EXTS = (".log", ".txt")
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: build_logs.py mirror --from FOLDER --to MIRROR"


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
