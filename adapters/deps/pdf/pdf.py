"""pdf.py: text out of PDFs, into a mirror folder the kernel can search.

    python adapters/deps/pdf/pdf.py mirror --from FOLDER --to MIRROR

Needs pypdf (BSD-3-Clause), pinned in requirements.txt beside this file:

    pip install -r adapters/deps/pdf/requirements.txt

For each .pdf under FOLDER it writes `MIRROR/<same relative path>.txt`, one
paragraph per page, each headed `== page N`, so the kernel's answer says which
page a passage came from. The person then points the kernel at MIRROR.

The contract every file reader shares: FOLDER is walked in sorted order,
skipping hidden files and folders; nothing is written inside FOLDER and no
original is changed; MIRROR inside FOLDER, or FOLDER inside MIRROR, is
refused; the same PDF always gives the same bytes; a file that can't be read
(corrupt, or encrypted with a password) is skipped, named on stderr with the
reason in plain words (`skipped a/b.pdf: password-protected`), and counted,
never a crash. pypdf's own warnings are kept out of the output: the person
sees one line per skipped file, ours.

A form's typed answers are not page text, so a filled-in form's fields are read
too, each as a `label: value` line at the end of the page its field sits on:
text fields, a checked box ("checked"; an unchecked one says nothing), the
chosen radio button or list entry. An empty field, a password field and a
button are left out.

A ligature (fi, fl, ff, ffi, ffl, st) that a PDF writer put in as one character
is read as the letters it stands for, so "ofﬁcial" is found as official;
nothing else in the text is changed.

What it can't do, said rather than hidden: a scanned page is a picture of
text, and has none to extract (the planned `ocr` add-on is for that). Columns
and tables come out in the order pypdf reads them, which isn't always the
order a person reads them.

If pypdf isn't installed it refuses and names the install; it never skips
quietly. Exit codes, the kernel's: 0 wrote at least one file; 42 nothing
readable; 2 refused.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

INSTALL = "pip install -r adapters/deps/pdf/requirements.txt"


LIGATURES = {
    0xFB00: "ff",
    0xFB01: "fi",
    0xFB02: "fl",
    0xFB03: "ffi",
    0xFB04: "ffl",
    0xFB05: "st",
    0xFB06: "st",
}
# The same ligatures as a PDF reader writes them when a font names a glyph it
# can't map: `/uniFB00` anywhere, and the font's own names (`/f_i`) only at the
# start of a word and before a letter, so a path like `a.com/f_irst` is left.
NAMED = {
    "f_f_i": "ffi",
    "f_f_l": "ffl",
    "f_f": "ff",
    "f_i": "fi",
    "f_l": "fl",
    "f_t": "ft",
    "s_t": "st",
    "longs_t": "st",
}
GLYPHS = re.compile(r"/uni(FB0[0-6])|(?<!\S)/(" + "|".join(NAMED) + r")(?=[A-Za-z])")


def unligature(text: str) -> str:
    """The letters a ligature stands for, in place of the ligature."""
    text = text.translate(LIGATURES)
    return GLYPHS.sub(lambda m: LIGATURES[int(m[1], 16)] if m[1] else NAMED[m[2]], text)


def up(field, key):
    """`key` of a form field, or of the nearest parent that has it."""
    for _ in range(32):  # a loop of parents is a damaged file
        if field is None:
            return None
        if key in field:
            return field[key]
        parent = field.get("/Parent")
        field = parent.get_object() if parent is not None else None
    return None


def shown(v) -> str:
    """A form value as text: a name without its slash, a string as it is."""
    if hasattr(v, "get_data"):
        v = v.get_data().decode("utf-8", "replace")
    elif isinstance(v, bytes):
        v = v.decode("utf-8", "replace")
    text = str(v).removeprefix("/")
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def answer(widget) -> str:
    """What a person filled into one form widget, "" when nothing: an empty
    field, an unchecked box, a button, a password."""
    kind = up(widget, "/FT")
    flags = int(up(widget, "/Ff") or 0)
    value = up(widget, "/V")
    state = widget.get("/AS")
    if kind == "/Tx" and not flags & (1 << 13 | 1 << 20):  # not password, file
        return shown(value) if value is not None else ""
    if kind == "/Btn" and not flags & (1 << 16):  # not a push button
        if flags & (1 << 15):  # a radio button: the group's chosen one
            if value is None or shown(value) == "Off" or state not in (None, value):
                return ""
            choice, opts = shown(value), up(widget, "/Opt")
            if opts and choice.isdigit() and int(choice) < len(opts):
                choice = shown(opts[int(choice)])
            return choice
        on = state if state is not None else value
        return "checked" if on is not None and shown(on) != "Off" else ""
    if kind == "/Ch" and value is not None:
        chosen = value if isinstance(value, list) else [value]
        names = {}
        for opt in up(widget, "/Opt") or []:
            opt = opt.get_object()
            if isinstance(opt, list) and len(opt) == 2:
                names[shown(opt[0])] = shown(opt[1])
        got = [shown(c) for c in chosen]
        return ", ".join(names.get(c, c) for c in got if c)
    return ""


def form_lines(page) -> list[str]:
    """`label: value` for each filled-in field with a widget on this page, in
    the page's own order, one line a field."""
    out, seen = [], set()
    for ref in page.get("/Annots") or []:
        try:
            w = ref.get_object()
            hidden = int(w.get("/F") or 0) & (2 | 32)  # hidden, or not viewable
            if w.get("/Subtype") != "/Widget" or hidden:
                continue
            got = answer(w)
            label = shown(up(w, "/TU") or up(w, "/T") or "")
        except Exception:  # one damaged widget never costs the page its text
            continue
        if got and (label, got) not in seen:
            seen.add((label, got))
            out.append(f"{label}: {got}" if label else got)
    return out


class Skip(ValueError):
    """A PDF that is not read, with the reason in plain words."""


def pages(path: Path) -> list[str]:
    """Each page's text, or Skip saying why not: empty, not a PDF at all,
    password-protected, or damaged."""
    from pypdf import PdfReader

    with open(path, "rb") as f:
        head = f.read(1024)
    if not head:
        raise Skip("empty file")
    if b"%PDF-" not in head:  # the spec lets the header sit in the first 1024 bytes
        raise Skip("not a PDF (it does not start with %PDF)")
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(""):
            raise Skip("password-protected; it can't be read without the password")
        return [
            "\n".join([(page.extract_text() or "").strip(), *form_lines(page)]).strip()
            for page in reader.pages
        ]
    except Skip:
        raise
    except Exception as e:  # pypdf raises many kinds for a damaged file
        raise Skip("damaged or cut short, so it can't be read") from e


def as_text(texts: list[str]) -> str:
    out = []
    for n, text in enumerate(map(unligature, texts), 1):
        lines = [ln.rstrip() for ln in text.splitlines()]
        body = "\n".join(ln for ln in lines if ln.strip())  # a page is one passage
        out.append(f"== page {n}\n{body}" if body else f"== page {n}")
    return "\n\n".join(out) + "\n"


def inside(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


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
    try:
        import pypdf  # noqa: F401
    except ImportError:
        print(f"refused: pdf needs pypdf: {INSTALL}", file=sys.stderr)
        return kernel.REFUSED
    src, dst = src.resolve(), dst.resolve()
    if not src.is_dir():
        print(f"refused: {src} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    if inside(dst, src) or inside(src, dst):
        print(
            "refused: the mirror and the folder can't be inside each other",
            file=sys.stderr,
        )
        return kernel.REFUSED
    logging.getLogger("pypdf").setLevel(logging.CRITICAL + 1)  # its chatter, not ours
    warnings.filterwarnings("ignore", module=r"pypdf(\.|$)")
    wrote = skipped = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() != ".pdf":
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if _goes_out(p, src):
            skipped += 1
            continue
        try:
            text = as_text(pages(p))
        except (OSError, Skip) as e:
            print(
                f"skipped {escaped(rel.as_posix())}: {escaped(str(e))}", file=sys.stderr
            )
            skipped += 1
            continue
        write_parts(dst, rel.as_posix(), text)
        wrote += 1
    print(f"wrote {wrote} files to {dst}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


def escaped(text: str) -> str:
    """Text taken from the person's files, safe to print: each control
    character (C0, DEL, C1) is shown as \\xNN, so a name can't move the cursor,
    set the window title or write the clipboard; the rest is left as it is."""
    out = []
    for c in text:
        n = ord(c)
        if 0xDC80 <= n <= 0xDCFF:  # a byte that isn't UTF-8, kept by the OS
            n -= 0xDC00
        elif not (n < 0x20 or 0x7F <= n < 0xA0):
            out.append(c)
            continue
        out.append(f"\\x{n:02x}")
    return "".join(out)


def main(argv: list[str]) -> int:
    if (
        len(argv) == 5
        and argv[0] == "mirror"
        and argv[1] == "--from"
        and argv[3] == "--to"
    ):
        return mirror(Path(argv[2]), Path(argv[4]))
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    raise SystemExit(main(sys.argv[1:]))
