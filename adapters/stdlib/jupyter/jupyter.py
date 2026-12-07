r"""jupyter.py: Jupyter notebooks: Markdown, code and text outputs as passages. Python 3.9+.

    python adapters/stdlib/jupyter/jupyter.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .ipynb files (hidden folders and files, and the
.ipynb_checkpoints folders Jupyter keeps, skipped) and writes each notebook as
text, one block for each cell, so a passage can be cited by its cell:

    notebook: Tide analysis (python3, python)

    cell 1 (markdown)
    # Tides at the estuary

    cell 2 (code)
    df = load("harbours.csv")
    output:
    6 rows

A cell's source is written as it is. For a code cell, its text outputs follow
under "output:" (printed text, a result's plain-text form, an error's name and
message), the first 20 lines of each. Pictures and other binary outputs are
left out, not guessed at. Raw cells are written as "raw". Notebooks in the older
nbformat 3 are read too.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file that is not a notebook is skipped and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

LINES = 20  # lines of one output kept


def joined(value) -> str:
    return (
        "".join(value)
        if isinstance(value, list)
        else value
        if isinstance(value, str)
        else ""
    )


def output_text(out: dict) -> str:
    kind = out.get("output_type")
    if kind == "stream":
        text = joined(out.get("text"))
    elif kind in ("execute_result", "display_data", "pyout"):
        data = out.get("data") if isinstance(out.get("data"), dict) else out
        text = joined(
            data.get("text/plain") if "text/plain" in data else data.get("text")
        )
    elif kind in ("error", "pyerr"):
        text = f"{out.get('ename', 'Error')}: {out.get('evalue', '')}".strip()
    else:
        text = ""
    lines = text.rstrip().splitlines()
    return "\n".join(lines[:LINES]) + (
        f"\n... {len(lines) - LINES} more lines" if len(lines) > LINES else ""
    )


def cells_of(nb: dict) -> list[dict]:
    if isinstance(nb.get("cells"), list):
        return nb["cells"]
    sheets = nb.get("worksheets")
    return (
        sheets[0].get("cells", [])
        if isinstance(sheets, list) and sheets and isinstance(sheets[0], dict)
        else []
    )


def convert(data: bytes) -> str | None:
    found = blocks(data)
    return "".join(b for b, _ in found) if found else None


def blocks(data: bytes) -> list[tuple[str, str]]:
    """The mirror's blocks, each with its place in the notebook: `notebook metadata`
    for its title, `cell N` for each cell. None of them when it has no cell
    with words."""
    nb = json.loads(data.decode("utf-8-sig"))
    if not isinstance(nb, dict) or not cells_of(nb):
        return []
    meta = nb.get("metadata") if isinstance(nb.get("metadata"), dict) else {}
    spec = meta.get("kernelspec") if isinstance(meta.get("kernelspec"), dict) else {}
    info = (
        meta.get("language_info") if isinstance(meta.get("language_info"), dict) else {}
    )
    title = (
        meta.get("title") or spec.get("display_name") or spec.get("name") or "notebook"
    )
    lang = ", ".join(
        x for x in (spec.get("name"), info.get("name") or spec.get("language")) if x
    )
    out = [
        (
            f"notebook: {title}" + (f" ({lang})" if lang else "") + "\n\n",
            "notebook metadata",
        )
    ]
    for n, cell in enumerate(cells_of(nb), 1):
        if not isinstance(cell, dict):
            continue
        kind = cell.get("cell_type", "raw")
        source = joined(
            cell.get("source") if "source" in cell else cell.get("input")
        ).rstrip()
        outputs = [
            t
            for t in (
                output_text(o) for o in cell.get("outputs", []) if isinstance(o, dict)
            )
            if t
        ]
        if not source and not outputs:
            continue
        block = f"cell {n} ({kind})\n{source}\n" if source else f"cell {n} ({kind})\n"
        for text in outputs:
            block += f"output:\n{text}\n"
        out.append((block + "\n", f"cell {n}"))
    return out if len(out) > 1 else []


def places(found: list[tuple[str, str]]) -> dict[str, str]:
    """The mirror contract's places (adapters/stdlib/ci/README.md): every
    passage of a cell's block, a blank line in its source starting a new one,
    at that cell."""
    out, at = {}, 1
    for block, place in found:
        lines = block.split("\n")[:-1]
        for i, s in enumerate(lines):
            if s.strip() and (i == 0 or not lines[i - 1].strip()):
                out[str(at + i)] = place
        at += len(lines)
    return out


EXTS = (".ipynb",)
ERRORS = (
    OSError,
    UnicodeDecodeError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    IndexError,
)

USAGE = "usage: jupyter.py mirror --from FOLDER --to MIRROR"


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
            found = blocks(path.read_bytes())
            if not found:
                skipped += 1
                continue
            text = "".join(b for b, _ in found)
            write_parts(dst, rel.as_posix(), text, places(found))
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
