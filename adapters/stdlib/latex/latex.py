r"""latex.py: LaTeX sources as plain prose, line for line. Python 3.9+.

    python adapters/stdlib/latex/latex.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .tex files (hidden folders and files skipped) and writes each
as the prose it holds, with the commands taken off. The mirror has the same
number of lines as the source and each line is the source's line, so a passage
found in the mirror is on that line of the .tex file:

    \section{Method}                 ->   Method
    We use \emph{two} \cite{smith}.  ->   We use two [smith].

What is dropped: comments, the preamble (but a `\title` and `\author` are kept
as "title:" and "author:"), math (inline, display and the equation, align and
similar environments), verbatim, listings and pictures, and the commands that
only lay a page out or name a thing (`\label`, `\ref`, `\usepackage`,
`\includegraphics`, `\vspace`, `\newcommand` and their kind) with their
arguments. What is kept: the text of a command's argument (`\section`,
`\textbf`, `\emph`, `\caption`, `\footnote`, `\href`), a citation as [key],
an `\item` as "- ", escaped characters as themselves, `--` and `---` as dashes,
and accents (an umlaut, an acute, a cedilla) as the letters they make.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read. A file is read as UTF-8, else as Windows-1252, else as
Latin-1: older papers often hold one byte of another encoding (a dash pasted
from a word processor), and a whole paper is not lost to it. A file with no
prose, one holding a NUL byte (UTF-16, or a binary), or one that cannot be
read, is skipped and counted.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

ACCENTS = {
    '"': "\u0308",
    "'": "\u0301",
    "`": "\u0300",
    "^": "\u0302",
    "~": "\u0303",
    "=": "\u0304",
    ".": "\u0307",
    "c": "\u0327",
    "v": "\u030c",
}
ENVS = ("equation|align|gather|multline|eqnarray|displaymath|math|verbatim|lstlisting|tikzpicture|minted|filecontents|"
        "flalign|alignat|split|array|picture|pgfpicture|algorithmic|algorithm2e|comment")  # fmt: skip
KILL_ENV = re.compile(r"\\begin\{(" + ENVS + r")\*?\}.*?\\end\{\1\*?\}", re.S)
KILL_MATH = re.compile(
    r"\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\\)\$[^$]*?(?<!\\)\$", re.S
)
DROP_ARG = ("label|ref|eqref|pageref|autoref|cref|Cref|usepackage|documentclass|bibliographystyle|bibliography|includegraphics|input|include|"
            "vspace|hspace|vspace\\*|hspace\\*|setlength|addtolength|pagestyle|thispagestyle|newcommand|renewcommand|providecommand|def|"
            "newtheorem|setcounter|addcontentsline|graphicspath|DeclareMathOperator|geometry|hypersetup|bibitem|index|glossary|color|"
            "begin|end|newenvironment|renewenvironment|lstset|captionsetup|pgfplotsset|tikzset|usetikzlibrary|usetheme|usecolortheme")  # fmt: skip
DROP = re.compile(
    r"\\(?:"
    + DROP_ARG
    + r")\*?(?:\s*\[[^\]]*\])*(?:\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})*"
)
CITE = re.compile(
    r"\\(?:cite[a-z]*|parencite|textcite|footcite|autocite)\*?(?:\s*\[[^\]]*\])*\s*\{([^{}]*)\}"
)
HREF = re.compile(r"\\href\s*\{[^{}]*\}\s*\{([^{}]*)\}")
FOOT = re.compile(r"\\footnote\s*\{([^{}]*)\}")
META = re.compile(r"\\(title|author|date)\s*(?:\[[^\]]*\])?\s*\{(.*)\}\s*$")
WORD = re.compile(r"\\([A-Za-z]+)\*?")


def keep_lines(m: re.Match) -> str:
    return "\n" * m.group(0).count("\n")


def accent(m: re.Match) -> str:
    return unicodedata.normalize("NFC", m.group(2) + ACCENTS[m.group(1)])


def line_text(text: str) -> str:
    """One line's commands taken off, its prose kept."""
    text = CITE.sub(lambda m: "[" + m.group(1).replace(" ", "") + "]", text)
    text = HREF.sub(r"\1", text)
    text = DROP.sub("", text)
    text = FOOT.sub(lambda m: " (" + m.group(1) + ")", text)
    text = re.sub(
        r"\\item\b\s*(?:\[([^\]]*)\])?",
        lambda m: "- " + (m.group(1) + " " if m.group(1) else ""),
        text,
    )
    text = re.sub(r"\\([\"'`^~=.])\s*\{?\\?([A-Za-z])\}?", accent, text)
    text = re.sub(
        r"\\([cv])(?:\s*\{([A-Za-z])\}|\s+([A-Za-z])(?![A-Za-z]))",
        lambda m: unicodedata.normalize(
            "NFC", (m.group(2) or m.group(3)) + ACCENTS[m.group(1)]
        ),
        text,
    )
    for tex, ch in (
        (r"\ss", "ß"),
        (r"\o", "ø"),
        (r"\O", "Ø"),
        (r"\ae", "æ"),
        (r"\AE", "Æ"),
        (r"\aa", "å"),
        (r"\AA", "Å"),
        (r"\l", "ł"),
        (r"\L", "Ł"),
        (r"\i", "ı"),
    ):
        text = re.sub(re.escape(tex) + r"(?![A-Za-z])\s*", ch, text)
    text = text.replace("\\\\", " ")
    for esc in "&%$_#{}":
        text = text.replace("\\" + esc, esc)
    text = WORD.sub("", text)
    text = (
        text.replace("---", "—")
        .replace("--", "–")
        .replace("``", "“")
        .replace("''", "”")
        .replace("~", " ")
    )
    text = text.replace("{", "").replace("}", "")
    return " ".join(text.split())


def decode(data: bytes) -> str:
    """A .tex file's text: UTF-8 (a byte-order mark dropped), else
    Windows-1252, else Latin-1, which reads any byte. A NUL byte is no
    text (UTF-16, or a binary), and is refused."""
    if b"\0" in data:
        raise ValueError("a NUL byte: not text")
    for codec in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(codec)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def convert(data: bytes) -> str | None:
    text = decode(data).replace("\r\n", "\n")
    text = re.sub(r"(?<!\\)%[^\n]*", "", text)
    text = KILL_ENV.sub(keep_lines, text)
    text = KILL_MATH.sub(keep_lines, text)
    lines = text.split("\n")
    start = next((i for i, raw in enumerate(lines) if "\\begin{document}" in raw), None)
    out = []
    for i, raw in enumerate(lines):
        if start is not None and i < start:  # the preamble: a title and an author only
            m = META.search(raw.strip())
            out.append(f"{m.group(1)}: {line_text(m.group(2))}" if m else "")
        else:
            out.append(line_text(raw))
    result = "\n".join(out)
    return result.rstrip("\n") + "\n" if result.strip() else None


EXTS = (".tex",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: latex.py mirror --from FOLDER --to MIRROR"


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


def places(text: str) -> dict[str, str]:
    """The mirror contract's places (adapters/stdlib/ci/README.md): the
    mirror is line for line, so the line each passage starts on is the
    source's same line."""
    lines = text.splitlines()
    return {str(i): f"line {i}" for i, s in enumerate(lines, 1)
            if s.strip() and (i == 1 or not lines[i - 2].strip())}  # fmt: skip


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
            write_parts(dst, rel.as_posix(), text, places(text))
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
