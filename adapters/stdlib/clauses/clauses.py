"""clauses.py: a long document as one sentence a passage, and what changed.

    python adapters/stdlib/clauses/clauses.py mirror --from FOLDER --to MIRROR
    python adapters/stdlib/clauses/clauses.py diff --old FILE --new FILE [--to FOLDER]

A policy, a contract or a set of terms is read by the kernel a paragraph at
a time, and a paragraph of a policy can hold ten promises. Asked "do they use
my email for ads?", the answer should be the one sentence that says so.

`mirror` writes, for each .txt, .md, .html or .htm under FOLDER,
`MIRROR/<same relative path>.txt` with one sentence a paragraph. A web page
is read as its blocks (paragraphs, headings, list items); the pdf add-on's
mirror (`== page N` headings over lines wrapped at the page's width) is read
as wrapped lines, each `== page N` kept as a paragraph of its own so an
answer still says which page. A heading or a paragraph's last line is a
short line, and ends its block, unless the next line goes on in lower case.
A sentence ends at . ! or ? (a closing quote or bracket may follow) before
a capital, a digit or an opening quote, but not after a short abbreviation
(e.g., Inc., U.S.) or a single initial. A sentence longer than one of
the kernel's chunks keeps its source's lines, so the kernel reads all of it.

`diff` reads two versions, splits each the same way, and says what changed,
sentence by sentence:

    reworded  old.txt:58 -> new.txt:60   (8 of 9 words kept)
      - We don't show you personalized ads based on your content ...
      + We don't show you personalized ads based on your content ..., unless ...
    added     new.txt:55   For example, Search may process ...
    removed   old.txt:54   ...
    same      312 sentences (4 differ only in spacing or punctuation)

Two sentences are the same when they hold the same words in the same order
(split the kernel's way, case aside). Of what's left, a removed and an
added sentence are paired as reworded when they share at least half their
words, the closest pair first. `--to FOLDER` also writes the new version's
added and reworded sentences, as FOLDER/<the new file's name>, so the
kernel can be asked about only what changed.

The contract every reader shares: hidden files and folders are skipped;
nothing is written inside FOLDER; the same folder gives the same bytes; a
file that isn't UTF-8 text is skipped and counted. Exit codes: mirror, 0
wrote at least one file, 42 nothing to read; diff, 0 the same, 42 something
changed; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

READS = (".txt", ".md", ".html", ".htm")
PAGE = re.compile(r"== page \d+")
SHORT = 0.75  # a line under this share of the file's wide lines ends its block
WIDE = 0.9  # which line is "wide": the 90th in a hundred, by length
SEP = "\0"  # where a block tag stood; splitlines() would cut at \x1c-\x1e
BR = "\x02"  # where a <br> stood, on a wrapped page: a line's end, not a block's
WRAPPED = 20  # a page that ends this many lines with <br> is wrapped text
KEEP = 0.5  # the share of words a removed and an added sentence share, to pair
BLOCK = re.compile(
    r"</?(?:p|div|li|ul|ol|h[1-6]|br|tr|td|th|table|section|article|header|"
    r"footer|blockquote|title|main|nav|figure|figcaption|dd|dt|dl|aside|pre|hr)\b[^>]*>",
    re.I,
)
LINE_BREAK = re.compile(r"<br\b[^>]*>", re.I)
#: words that end in a full stop and don't end a sentence, lower case
ABBREV = {"e.g", "i.e", "etc", "inc", "ltd", "corp", "co", "mr", "mrs", "ms",
          "dr", "st", "vs", "no", "jr", "sr", "u.s", "u.k", "approx", "fig"}  # fmt: skip
STOP = re.compile(r"[.!?:][\"'”’)\]]*$")  # a line that ends a sentence
END = re.compile(r"[.!?][\"'”’)\]]*\s+(?=[A-Z0-9\"'“‘(])")


def blocks_of_html(text: str) -> list[tuple[int, str]]:
    """A page's blocks, each with the line it starts on: each block tag marked,
    then the kernel's own reading of a page (`html_text`), which drops scripts,
    styles and comments, a mark inside them too, and keeps every line. A
    `<br>` ends a block, as an address's or a name's lines want, except on a
    page that ends WRAPPED lines or more with one: that is a printed report
    saved as a page, its every line ended with a `<br>`, and its lines are
    read as wrapped lines (`broken`), so a sentence is not cut where the
    printed line ended."""
    wrapped = len(LINE_BREAK.findall(text)) >= WRAPPED
    if wrapped:
        text = LINE_BREAK.sub(BR, text)
    text = BLOCK.sub(lambda m: SEP + "\n" * m.group(0).count("\n"), text)
    text = kernel.html_text(text)
    out, para, start = [], [], 0
    for i, line in enumerate(text.splitlines() + [SEP], 1):
        for k, part in enumerate(line.split(SEP)):
            if k:  # a block's edge
                if para:
                    out.append((start, "\n".join(para)))
                para = []
            if part := " ".join(part.split()):
                if not para:
                    start = i
                para.append(part)
        if not line.strip() and para:  # a blank line ends a block too
            out.append((start, "\n".join(para)))
            para = []
    return broken(out) if wrapped else out


def broken(blocks: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Blocks whose lines a `<br>` ended, cut where a paragraph ends: at two
    breaks in a row, or at a short line (under SHORT of the page's wide broken
    lines) unless the next goes on in lower case, as `blocks_of_text` reads
    wrapped lines; and before a short line that follows a sentence's end, a
    heading's or a one-line paragraph's. Each part keeps its block's first line, and holds one
    sentence a line (`fit`), so the kernel, which cuts a long paragraph
    between its lines, never cuts inside a sentence."""
    lines = [len(seg.strip()) for _, b in blocks if BR in b for seg in b.split(BR)]
    sizes = sorted(n for n in lines if n)
    wide = sizes[int(WIDE * (len(sizes) - 1))] if sizes else 0
    out: list[tuple[int, str]] = []
    for start, block in blocks:
        if BR not in block:
            out.append((start, block))
            continue
        segs = [" ".join(seg.split()) for seg in block.split(BR)]
        para: list[str] = []
        for j, seg in enumerate(segs):
            if not seg:  # two breaks in a row, or one at an edge
                if para and j + 1 < len(segs):
                    out.append((start, flowed(para)))
                    para = []
                continue
            short = len(seg) < SHORT * wide
            if short and para and STOP.search(para[-1]):  # a heading's own
                out.append((start, flowed(para)))
                para = []
            para.append(seg)
            nxt = next((x for x in segs[j + 1 :] if x), "")
            if short and (not nxt[:1].islower() or STOP.search(seg)):
                out.append((start, flowed(para)))
                para = []
        if para:
            out.append((start, flowed(para)))
    return out


def flowed(lines: list[str]) -> str:
    """A paragraph's printed lines as its sentences, one a line."""
    return "\n".join(one_line(s) for s in sentences("\n".join(lines)))


def blocks_of_text(text: str, wrapped: bool) -> list[tuple[int, str]]:
    """Paragraphs (and, for wrapped lines, short-line breaks), each with the
    line it starts on; a `== page N` line is a block of its own."""
    lines = text.splitlines()
    wide = 0
    if wrapped:
        sizes = sorted(
            len(s.strip()) for s in lines if s.strip() and not PAGE.fullmatch(s.strip())
        )
        wide = sizes[int(WIDE * (len(sizes) - 1))] if sizes else 0
    out: list[tuple[int, str]] = []
    para: list[str] = []
    start = 0
    held: list[tuple[int, str]] = []  # a page heading met mid-sentence

    def close() -> None:
        nonlocal para
        if para:
            out.append((start, "\n".join(para)))
            para = []
        out.extend(held)
        held.clear()

    for i, raw in enumerate(lines, 1):
        line = " ".join(raw.split())
        if not line:
            if not wrapped:
                close()
            continue
        if PAGE.fullmatch(line):
            if para and not STOP.search(para[-1]):
                held.append((i, line))  # the sentence may go on over the page
            else:
                close()
                out.append((i, line))
            continue
        if not para:
            start = i
        para.append(line)
        if wrapped and len(line) < SHORT * wide:
            nxt = next(
                (
                    s.strip()
                    for s in lines[i:]
                    if s.strip() and not PAGE.fullmatch(s.strip())
                ),
                "",
            )
            if not nxt[:1].islower() or STOP.search(line):
                close()
    close()
    return out


def sentences(block: str) -> list[str]:
    """A block cut at each sentence's end."""
    out, last = [], 0
    for m in END.finditer(block):
        before = block[last : m.start()].split()
        word = before[-1].lower().rstrip(".") if before else ""
        if word in ABBREV or (len(word) == 1 and word.isalpha()):
            continue
        out.append(block[last : m.end()].strip())
        last = m.end()
    tail = block[last:].strip()
    return out + ([tail] if tail else [])


def one_line(sentence: str) -> str:
    """A sentence on one line; or, longer than one of the kernel's chunks, on
    its source's own lines, a line longer than that cut at a space. The kernel
    keeps only a line's first MAX_CHUNK characters, and cuts a longer
    paragraph between its lines, so every word of it is still read. A chat
    export holds no full stops, and its sentence can run for pages."""
    one = " ".join(sentence.split())
    if len(one) <= kernel.MAX_CHUNK:
        return one
    out = []
    for line in sentence.splitlines():
        line = " ".join(line.split())
        while len(line) > kernel.MAX_CHUNK:
            cut = line.rfind(" ", 1, kernel.MAX_CHUNK + 1)
            cut = cut if cut > 0 else kernel.MAX_CHUNK
            out.append(line[:cut])
            line = line[cut:].lstrip()
        if line:
            out.append(line)
    return "\n".join(out)


def clauses(text: str, name: str) -> list[tuple[int, str]]:
    """Every sentence of a document, each with the line its block starts on."""
    if Path(name).suffix.lower() in (".html", ".htm"):
        blocks = blocks_of_html(text)
    else:
        wrapped = any(PAGE.fullmatch(s.strip()) for s in text.splitlines())
        blocks = blocks_of_text(text, wrapped)
    return [(n, one_line(s)) for n, b in blocks for s in sentences(b)]


def as_text(found: list[tuple[int, str]]) -> str:
    return "".join(s + "\n\n" for _, s in found).rstrip("\n") + "\n" if found else ""


def inside(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


def read(p: Path) -> str | None:
    try:
        raw = p.read_bytes()
        return None if b"\0" in raw[: kernel.SNIFF] else raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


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


def mirror(src: Path, dst: Path) -> int:
    src, dst = src.resolve(), dst.resolve()
    if not src.is_dir():
        print(f"refused: {src} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    if inside(dst, src) or inside(src, dst):
        print("refused: the mirror and the folder can't be inside each other",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    wrote = skipped = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in READS:
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if _goes_out(p, src):
            skipped += 1
            continue
        text = read(p)
        if text is None:
            skipped += 1
            continue
        write_parts(dst, rel.as_posix(), as_text(clauses(text, p.name)))
        wrote += 1
    print(f"wrote {wrote} files to {dst}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


def key(s: str) -> tuple[str, ...]:
    return tuple(w.lower() for w in kernel.words(s))


def compare(old: list[tuple[int, str]], new: list[tuple[int, str]]) -> dict:
    """What changed between two versions' sentences: same, removed, added and
    reworded (a removed and an added sentence sharing at least KEEP of their
    words, the closest first)."""
    left: dict[tuple, list] = {}
    for c in old:
        left.setdefault(key(c[1]), []).append(c)
    same = spacing = 0
    added = []
    for c in new:
        k = key(c[1])
        if left.get(k):
            o = left[k].pop(0)
            same += 1
            spacing += o[1] != c[1]
        else:
            added.append(c)
    removed = sorted((c for cs in left.values() for c in cs), key=lambda c: c[0])
    pairs = []
    for i, o in enumerate(removed):
        ow = set(key(o[1]))
        for j, a in enumerate(added):
            aw = set(key(a[1]))
            kept = len(ow & aw)
            share = kept / max(len(ow | aw), 1)
            if ow and aw and share >= KEEP:
                pairs.append((-share, o[0], a[0], i, j, kept, len(ow | aw)))
    reworded, used_o, used_a = [], set(), set()
    for _, _, _, i, j, kept, of in sorted(pairs):
        if i not in used_o and j not in used_a:
            used_o.add(i)
            used_a.add(j)
            reworded.append((removed[i], added[j], kept, of))
    return {
        "same": same,
        "spacing": spacing,
        "reworded": sorted(reworded, key=lambda r: (r[1][0], r[0][0])),
        "added": [a for j, a in enumerate(added) if j not in used_a],
        "removed": [o for i, o in enumerate(removed) if i not in used_o],
    }


def one(sentence: str) -> str:
    """A sentence as one line, as diff prints it."""
    return " ".join(sentence.split())


def diff(old: Path, new: Path, to: Path | None) -> int:
    texts = []
    for p in (old, new):
        if not p.is_file() or (t := read(p)) is None:
            print(f"refused: {p} is not a text file", file=sys.stderr)
            return kernel.REFUSED
        texts.append(t)
    if to is not None and (inside(to.resolve(), old.resolve().parent)
                           or inside(to.resolve(), new.resolve().parent)):  # fmt: skip
        print("refused: --to can't be beside or inside the versions", file=sys.stderr)
        return kernel.REFUSED
    got = compare(clauses(texts[0], old.name), clauses(texts[1], new.name))
    for o, a, kept, of in got["reworded"]:
        print(
            f"reworded  {old.name}:{o[0]} -> {new.name}:{a[0]}   ({kept} of {of} words kept)"
        )
        print(f"  - {one(o[1])}\n  + {one(a[1])}")
    for a in got["added"]:
        print(f"added     {new.name}:{a[0]}   {one(a[1])}")
    for o in got["removed"]:
        print(f"removed   {old.name}:{o[0]}   {one(o[1])}")
    print(f"same      {got['same']} sentences ({got['spacing']} differ only in "
          "spacing or punctuation)")  # fmt: skip
    changed = [a for _, a, _, _ in got["reworded"]] + got["added"]
    if to is not None:
        to.mkdir(parents=True, exist_ok=True)
        with open(to / new.name, "w", encoding="utf-8", newline="\n") as f:
            f.write(as_text(sorted(changed)))
    return kernel.ESCALATE if changed or got["removed"] else kernel.ALIVE


def main(argv: list[str]) -> int:
    if (
        len(argv) == 5
        and argv[0] == "mirror"
        and argv[1] == "--from"
        and argv[3] == "--to"
    ):
        return mirror(Path(argv[2]), Path(argv[4]))
    if (
        len(argv) in (5, 7)
        and argv[0] == "diff"
        and argv[1] == "--old"
        and argv[3] == "--new"
    ):
        if len(argv) == 5 or argv[5] == "--to":
            return diff(
                Path(argv[2]), Path(argv[4]), Path(argv[6]) if len(argv) == 7 else None
            )
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
