"""git_history.py: commit messages and diffs as a dated pile. Python 3.9+.

    python adapters/stdlib/git-history/git_history.py \\
        mirror --from FOLDER --to MIRROR [--messages]

Calls the git program (never linked) for each commit in FOLDER: its day,
its subject, its body, and its diff. Each commit is written to MIRROR as
<hash>.txt. With --messages the diff is left out: a diff carries other
people's dates, and the kernel dates a line by the nearest date above it,
so a commit pile with diffs is dated by what the diffs say. Messages alone
are dated by the commit. Hidden folders are left to git; this add-on does not walk them.

    wrote 2 files to MIRROR; skipped 0

It only reads. A folder that is not a git history, or that has no commit,
is nothing there. Exit codes, the kernel's: 0 wrote some; 42 nothing there;
2 refused (no git program, FOLDER is not a folder, or MIRROR and FOLDER
are inside one another).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = "usage: git_history.py mirror --from FOLDER --to MIRROR [--messages]"

GIT_ENV = {"LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"}


def _git(folder: Path, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, **GIT_ENV}
    return subprocess.run(
        [
            "git",
            "-C",
            str(folder),
            "-c",
            "i18n.logOutputEncoding=utf-8",
            "-c",
            "log.showSignature=false",
            "-c",
            "core.quotepath=false",
            *args,
        ],
        capture_output=True,
        text=True,
        env=env,
    )


def hashes_of(folder: Path) -> list[str] | None:
    """Commit hashes oldest first, or None if FOLDER is not a git history."""
    got = _git(folder, "rev-parse", "--is-inside-work-tree")
    if got.returncode != 0 or got.stdout.strip() != "true":
        return None
    got = _git(folder, "log", "--reverse", "--format=%H")
    if got.returncode != 0:
        return None
    return [h for h in got.stdout.splitlines() if h]


def commit_text(folder: Path, hexhash: str, diff: bool = True) -> str | None:
    got = _git(
        folder,
        "show",
        *([] if diff else ["--no-patch"]),
        "--no-color",
        "--date=format:%Y-%m-%d",
        "--pretty=format:commit %H%ndate: %ad%nsubject: %s%n%n%b",
        hexhash,
        "--",
    )
    if got.returncode != 0:
        return None
    text = got.stdout.replace("\r\n", "\n").replace("\r", "\n").rstrip() + "\n"
    return text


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


def mirror(src: Path, dst: Path, diff: bool = True) -> tuple[int, int]:
    hashes = hashes_of(src)
    if hashes is None:
        return 0, 0
    wrote = skipped = 0
    for hexhash in hashes:
        text = commit_text(src, hexhash, diff)
        if text is None:
            skipped += 1
            continue
        write_parts(dst, hexhash, text)
        wrote += 1
    return wrote, skipped


# differs on purpose: it takes --messages, and needs the git program
def main(argv: list[str]) -> int:
    diff = "--messages" not in argv
    argv = [a for a in argv if a != "--messages"]
    opts = dict(zip(argv[1::2], argv[2::2])) if argv[:1] == ["mirror"] else {}
    if len(argv) != 5 or sorted(opts) != ["--from", "--to"]:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if shutil.which("git") is None:
        print("refused: the git program is not installed", file=sys.stderr)
        return kernel.REFUSED
    if not Path(opts["--from"]).is_dir():
        print(f"refused: not a folder: {opts['--from']}", file=sys.stderr)
        return kernel.REFUSED
    src, dst = Path(opts["--from"]).resolve(), Path(opts["--to"]).resolve()
    if _within(dst, src) or _within(src, dst):
        print(
            "refused: MIRROR and FOLDER must not be inside one another",
            file=sys.stderr,
        )
        return kernel.REFUSED
    wrote, skipped = mirror(src, dst, diff)
    print(f"wrote {wrote} files to {opts['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
