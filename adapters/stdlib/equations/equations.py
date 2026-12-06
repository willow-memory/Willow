r"""equations.py: each displayed equation in LaTeX sources as a passage of its
own, with the sentences around it and its label. Python 3.9+.

    python adapters/stdlib/equations/equations.py mirror --from FOLDER --to MIRROR

The latex add-on drops math to keep a paper's prose; this keeps what it
drops. Walks FOLDER for .tex files (hidden folders and files skipped) and
writes, for each one that has a displayed equation, one passage per
equation, a blank line between them:

    main.tex line 120, label eq:oz
    The Ornstein-Zernike relation reads
    h(r) = c(r) + \rho \int c(|\mathbf{r}-\mathbf{r}'|) h(r') d\mathbf{r}'
    where $c(r)$ is the direct correlation function.

The first line cites the equation's own line in the .tex file and its
labels; then the end of the prose before it, the equation as its source
writes it (whitespace collapsed, `\label`, `\nonumber` and `\notag` taken
out), and the start of the prose after it. The math is never rewritten, so
a passage can be quoted back against the paper. Context is trimmed so a
passage fits in one of the kernel's chunks (`kernel.MAX_CHUNK`); an
equation longer than that alone is written over several lines, each cut at a
space and none longer than a chunk, since the kernel reads only a line's
first MAX_CHUNK characters: joined with a space, they are the equation as it
was.

Displayed means the equation, align, gather, multline, eqnarray,
displaymath, flalign and alignat environments (starred or not), `\[ ... \]`
and `$$ ... $$`, after `\begin{document}` when there is one. A macro the
file defines without arguments as one of those openings or closings
(`\def\be{\begin{equation}}`, `\newcommand{\ee}{\end{equation}}`) is read
as what it stands for. Inline math stays in the prose around it.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file is read as UTF-8, else as Windows-1252, else
as Latin-1: older papers often hold one byte of another encoding (a dash
pasted from a word processor), and a whole paper is not lost to it. A file
with no displayed equation, or that cannot be read, is skipped and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused
(FOLDER is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

ENVS = "equation|align|gather|multline|eqnarray|displaymath|flalign|alignat"
DISPLAY = re.compile(
    r"\\begin\{(?P<env>"
    + ENVS
    + r")(?P<star>\*?)\}(?:\{[^{}]*\})?(?P<a>.*?)\\end\{(?P=env)(?P=star)\}"
    r"|(?<!\\)\\\[(?P<b>.*?)(?<!\\)\\\]"
    r"|(?<!\\)\$\$(?P<c>.*?)(?<!\\)\$\$",
    re.S,
)
OPENS = r"\\begin\{(?:" + ENVS + r")\*?\}|\\end\{(?:" + ENVS + r")\*?\}|\\\[|\\\]"
MACRO = re.compile(
    r"\\(?:def\s*\\(?P<d>[A-Za-z]+)|(?:re)?newcommand\*?\s*\{?\\(?P<n>[A-Za-z]+)\}?)"
    r"\s*\{\s*(?P<body>" + OPENS + r")\s*\}"
)
LABEL = re.compile(r"\\label\s*\{([^{}]*)\}")
NONUMBER = re.compile(r"\\(?:nonumber|notag)\b")
COMMENT = re.compile(r"(?<!\\)%[^\n]*")
SENTENCE_END = re.compile(r"[.!?:](?=\s)")
SKIP_ENVS = re.compile(
    r"\\begin\{(comment|verbatim|lstlisting|minted)\}.*?\\end\{\1\}", re.S
)

AFTER = 160  # characters of prose after an equation, at most
EXTS = (".tex",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)
USAGE = "usage: equations.py mirror --from FOLDER --to MIRROR"


def _blank(m: re.Match) -> str:
    """A match replaced by its newlines only, so every line keeps its number."""
    return "\n" * m.group(0).count("\n")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _fit(eq: str) -> str:
    """An equation on lines of at most one chunk each, cut at a space (or, a
    run with none, at the chunk's end): the kernel keeps only a line's first
    MAX_CHUNK characters, and cuts a longer passage between its lines."""
    out = []
    while len(eq) > kernel.MAX_CHUNK:
        cut = eq.rfind(" ", 1, kernel.MAX_CHUNK + 1)
        cut = cut if cut > 0 else kernel.MAX_CHUNK
        out.append(eq[:cut])
        eq = eq[cut:].lstrip()
    return "\n".join(out + [eq]) if eq else "\n".join(out)


def expand(text: str) -> str:
    """The file's argument-less macros for a display's opening or closing read
    as what they stand for; their definitions blanked, line count kept."""
    names = {}
    for m in MACRO.finditer(text):
        names[m.group("d") or m.group("n")] = m.group("body")
    if not names:
        return text
    text = MACRO.sub(_blank, text)
    pattern = re.compile(
        r"\\(" + "|".join(sorted(names, key=len, reverse=True)) + r")(?![A-Za-z])"
    )
    return pattern.sub(lambda m: names[m.group(1)], text)


def _before(prose: str, room: int) -> str:
    """The end of the prose before an equation: its last paragraph, cut on the
    left at a sentence's start so it fits in `room` characters."""
    para = _flat(re.split(r"\n\s*\n", prose)[-1])
    if len(para) <= room:
        return para
    tail = para[len(para) - room :]
    m = SENTENCE_END.search(tail)
    if m and m.end() < len(tail) - 1:
        return tail[m.end() :].strip()
    if para[len(para) - room - 1] == " ":  # the cut fell between two words
        return tail
    cut = tail.find(" ")
    return tail[cut + 1 :] if cut >= 0 else ""


def _first_para(prose: str) -> str:
    """The paragraph an equation's closing line goes on with: none when a
    blank line follows the equation."""
    if re.match(r"[ \t]*\n[ \t]*\n", prose):
        return ""
    return re.split(r"\n\s*\n", prose.lstrip(), maxsplit=1)[0]


def _after(prose: str, room: int) -> str:
    """The start of the prose after an equation: up to its first sentence's
    end, within its paragraph and `room` characters."""
    para = _flat(_first_para(prose))
    m = SENTENCE_END.search(para)
    if m:
        para = para[: m.end()]
    if len(para) <= room:
        return para
    cut = para.rfind(" ", 0, room + 1)
    return para[:cut] if cut > 0 else ""


def decode(data: bytes) -> str:
    """A .tex file's text: UTF-8 (a byte-order mark dropped), else
    Windows-1252, else Latin-1, which reads any byte."""
    for codec in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(codec)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def passages(data: bytes, name: str) -> list[str]:
    """One passage per displayed equation in a .tex file's bytes; `name` is
    the file's relative path, for the citation line."""
    return [p for p, _, _ in placed(data, name)]


def placed(data: bytes, name: str) -> list[tuple[str, int, int]]:
    """Each passage, with the first and last of the file's lines it was drawn
    from: the paragraph before it, the equation, and the one after."""
    text = decode(data).replace("\r\n", "\n")
    text = COMMENT.sub("", text)
    text = SKIP_ENVS.sub(_blank, text)
    text = expand(text)
    start = text.find("\\begin{document}")
    begin = start if start >= 0 else 0
    end = text.find("\\end{document}", begin)
    text = text[: end if end >= 0 else len(text)]
    found = list(DISPLAY.finditer(text, begin))
    out: list[tuple[str, int, int]] = []
    for i, m in enumerate(found):
        body = (
            m.group("a")
            if m.group("a") is not None
            else m.group("b")
            if m.group("b") is not None
            else m.group("c")
        )
        labels = LABEL.findall(body)
        eq = _flat(NONUMBER.sub("", LABEL.sub("", body)))
        if not eq:
            continue
        line = text.count("\n", 0, m.start()) + 1
        head = f"{name} line {line}" + (
            ", label " + ", ".join(x.strip() for x in labels) if labels else ""
        )
        prev_end = found[i - 1].end() if i else begin
        next_start = found[i + 1].start() if i + 1 < len(found) else len(text)
        room = kernel.MAX_CHUNK - len(head) - len(eq) - 4  # the newlines between
        after = _after(text[m.end() : next_start], min(AFTER, max(room // 2, 0)))
        room -= len(after)
        before = _before(
            text[prev_end : m.start()].replace("\\begin{document}", ""), max(room, 0)
        )
        first = line
        if before:  # from the start of the paragraph it ends
            seg = text[prev_end : m.start()]
            gaps = list(re.finditer(r"\n\s*\n", seg))
            at = gaps[-1].end() if gaps else 0
            at += len(seg[at:]) - len(seg[at:].lstrip())
            first = text.count("\n", 0, prev_end + at) + 1
        last = text.count("\n", 0, m.end()) + 1
        if after:  # to the end of the paragraph it starts
            seg = text[m.end() : next_start]
            lead = len(seg) - len(seg.lstrip())
            last = text.count("\n", 0, m.end() + lead + len(_first_para(seg))) + 1
        out.append(
            ("\n".join(x for x in (head, before, _fit(eq), after) if x), first, last)
        )
    return out


def places(found: list[tuple[str, int, int]]) -> dict[str, str]:
    """The mirror contract's places (adapters/stdlib/ci/README.md): each
    passage's mirror line, a blank line between passages, to the lines of
    the .tex file it was drawn from. Its first line cites the equation's own
    line, inside them."""
    out, line = {}, 1
    for text, first, last in found:
        out[str(line)] = f"line {first}" if first == last else f"lines {first}-{last}"
        line += text.count("\n") + 2
    return out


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


# differs on purpose: a file is its equations' passages, counted
def mirror(src: Path, dst: Path) -> tuple[int, int, int]:
    """Write the passages of `src` into `dst`. Returns (files written,
    equations, files skipped)."""
    wrote = count = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            found = placed(path.read_bytes(), rel.as_posix())
            if not found:
                skipped += 1
                continue
            text = "\n\n".join(p for p, _, _ in found) + "\n"
            write_parts(dst, rel.as_posix(), text, places(found))
        except ERRORS:
            skipped += 1
            continue
        wrote += 1
        count += len(found)
    return wrote, count, skipped


# differs on purpose: it says how many equations it found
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
    wrote, count, skipped = mirror(src, dst)
    print(f"found {count} equations")
    print(f"wrote {wrote} files to {opts['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
