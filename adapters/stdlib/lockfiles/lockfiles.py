r"""lockfiles.py: Lockfiles as passages: each locked package and version. Python 3.9+.

    python adapters/stdlib/lockfiles/lockfiles.py mirror --from FOLDER --to MIRROR

Walks FOLDER for lockfiles by name (hidden folders and files skipped):
package-lock.json, yarn.lock, pnpm-lock.yaml, Cargo.lock, poetry.lock, uv.lock
and go.sum. Each is written as a heading and a line for each locked package, in
name order:

    lockfile: package-lock.json (npm), 3 packages
    lodash 4.17.21
    left-pad 1.3.0
    left-pad 0.0.3

so a question like "which version of lodash is locked?" finds a line. A package
locked at two versions is two lines; a line repeated is written once. Integrity
hashes, resolved addresses and the dependency lists are not copied. Python 3.9
has no TOML reader, so Cargo.lock, poetry.lock and uv.lock are read by their
`[[package]]` blocks' `name` and `version` lines; pnpm-lock.yaml and yarn.lock
are read by the shape of their package keys. A file with no package, or of a
kind it does not know by name, is skipped and counted.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

KINDS = {
    "package-lock.json": "npm", "yarn.lock": "yarn", "pnpm-lock.yaml": "pnpm",
    "cargo.lock": "cargo", "poetry.lock": "poetry", "uv.lock": "uv", "go.sum": "go",
}  # fmt: skip
PNPM = re.compile(
    r"""^ {2,4}['"]?/?(@?[^@'"\s/]+(?:/[^@'"\s/]+)?)[@/]([0-9][^'":(\s]*)"""
)
YARN_KEY = re.compile(r'^"?(@?[^@"\s,]+(?:/[^@"\s,]+)?)@')
TOML_VALUE = re.compile(r'^(name|version)\s*=\s*"([^"]*)"')


def kind_of(name: str) -> str:
    low = name.lower()
    return next((k for f, k in KINDS.items() if low.endswith(f)), "")


def npm(doc: dict) -> set[tuple[str, str]]:
    found = set()
    packages = doc.get("packages")
    if isinstance(packages, dict):
        for path, meta in packages.items():
            if path and isinstance(meta, dict) and isinstance(meta.get("version"), str):
                found.add((path.rsplit("node_modules/", 1)[-1], meta["version"]))
    else:

        def walk(deps: object) -> None:
            for name, meta in (deps if isinstance(deps, dict) else {}).items():
                if isinstance(meta, dict) and isinstance(meta.get("version"), str):
                    found.add((name, meta["version"]))
                    walk(meta.get("dependencies"))

        walk(doc.get("dependencies"))
    return found


def toml_blocks(text: str) -> set[tuple[str, str]]:
    found, cur, active = set(), {}, False
    for line in text.splitlines() + ["[[package]]"]:
        s = line.strip()
        if s.startswith("["):  # a header ends the block being read
            if "name" in cur and "version" in cur:
                found.add((cur["name"], cur["version"]))
            cur, active = (
                {},
                s == "[[package]]",
            )  # [package.metadata] keys are not the package's
        elif active and not line.startswith((" ", "\t")):
            m = TOML_VALUE.match(s)
            if m and m.group(1) not in cur:
                cur[m.group(1)] = m.group(2)
    return found


def pnpm(text: str) -> set[tuple[str, str]]:
    found, inside = set(), False
    for line in text.splitlines():
        if line and not line.startswith((" ", "#")):
            inside = line.rstrip(":") in ("packages", "snapshots")
        elif inside and (m := PNPM.match(line)):
            found.add((m.group(1), m.group(2)))
    return found


def yarn(text: str) -> set[tuple[str, str]]:
    found, name = set(), ""
    for line in text.splitlines():
        if line and not line.startswith((" ", "#")) and line.rstrip().endswith(":"):
            m = YARN_KEY.match(line)
            name = m.group(1) if m else ""
        elif name and (m := re.match(r'^\s+version:?\s+"?([^"\s]+)"?\s*$', line)):
            found.add((name, m.group(1)))
            name = ""
    return found


def gosum(text: str) -> set[tuple[str, str]]:
    found = set()
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2].startswith("h1:"):
            found.add((parts[0], parts[1].removesuffix("/go.mod")))
    return found


def convert(data: bytes, name: str = "") -> str | None:
    kind = kind_of(name)
    if not kind:
        return None
    text = data.decode("utf-8-sig")
    if kind == "npm":
        doc = json.loads(text)
        found = npm(doc) if isinstance(doc, dict) else set()
    elif kind in ("cargo", "poetry", "uv"):
        found = toml_blocks(text)
    else:
        found = {"pnpm": pnpm, "yarn": yarn, "go": gosum}[kind](text)
    if not found:
        return None
    n = len(found)
    lines = [
        f"{p} {v}"
        for p, v in sorted(found, key=lambda pv: (pv[0].lower(), pv[0], pv[1]))
    ]
    return (
        f"lockfile: {Path(name).name} ({kind}), {n} package{'s' if n != 1 else ''}\n"
        + "\n".join(lines)
        + "\n"
    )


EXTS = (
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "cargo.lock",
    "poetry.lock",
    "uv.lock",
    "go.sum",
)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: lockfiles.py mirror --from FOLDER --to MIRROR"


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


# differs on purpose: convert needs the file's name, for its ecosystem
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
