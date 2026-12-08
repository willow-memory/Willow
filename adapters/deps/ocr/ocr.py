"""ocr.py: text out of photos of letters and scanned PDFs, into a mirror.

    python adapters/deps/ocr/ocr.py mirror --from FOLDER --to MIRROR [--lang LANGS]

Needs Pillow (MIT-CMU) and pypdf (BSD-3-Clause), pinned in requirements.txt
beside this file, and the tesseract program (Apache-2.0), run, never linked:

    pip install -r adapters/deps/ocr/requirements.txt
    sudo apt install tesseract-ocr     # or: brew install tesseract

Each picture is handed to tesseract on its standard input and its text read
from its standard output, so nothing is written for it, not even a scratch
file.

For each picture under FOLDER (.png, .jpg, .jpeg, .tif, .tiff, .bmp, .gif,
.webp) and each PDF with a scanned page, it writes `MIRROR/<same relative
path>.txt`: the text tesseract reads, its paragraphs kept, a TIFF's or a
PDF's pages each headed `== page N`. A PDF page with text of its own is left
to the pdf add-on, which reads it exactly; only a page with none, a picture
of a page, is read here. LANGS is tesseract's (eng unless --lang says;
deu, fra, eng+fra), each one a language pack installed beside tesseract.

The contract every file reader shares: FOLDER is walked in sorted order,
skipping hidden files and folders; nothing is written inside FOLDER and no
original is changed; MIRROR inside FOLDER, or FOLDER inside MIRROR, is
refused; the same file always gives the same bytes from the same tesseract;
a file that can't be read (corrupt, password-protected, not the kind of file
its name says, or a picture too big to open safely) is skipped, named on
stderr with the reason in plain words (`skipped a/b.pdf: password-protected`),
and counted, never a crash, and so is one with no text in it. The libraries'
own warnings are kept out of the output: one line per skipped file, ours.

OCR guesses: a word it misreads is in the mirror misread. What it wrote is
the mirror's, never the original's; the kernel cites the mirror's line.

Without Pillow, pypdf or the tesseract program it refuses and
names the install; it never skips quietly. Exit codes, the kernel's: 0
wrote at least one file; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import json
import io
import logging
import os
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

INSTALL = "pip install -r adapters/deps/ocr/requirements.txt"
PROGRAM = "the tesseract program: apt install tesseract-ocr, or brew install tesseract"
PICTURES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp")


class Skip(ValueError):
    """A file that is not read, with the reason in plain words."""


def tidy(text: str) -> str:
    """tesseract's text with its form feed gone, lines' ends trimmed and
    runs of blank lines made one: its paragraphs, the kernel's passages."""
    out: list[str] = []
    for line in text.replace("\x0c", "").splitlines():
        line = line.rstrip()
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip("\n")


def tesseract(tess: str, *args: str, given: bytes = b"") -> str:
    """What tesseract prints for `args`, `given` on its standard input:
    pipes only, never a file, never /dev/null."""
    got = subprocess.run([tess, *args], input=given, capture_output=True)
    if got.returncode != 0:
        raise RuntimeError(got.stderr.decode("utf-8", "replace").strip()[:200])
    return got.stdout.decode("utf-8", "replace")


def read(tess: str, image, lang: str) -> str:
    """One picture's text: handed to tesseract as a PNG on its standard input."""
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "PNG")
    return tidy(tesseract(tess, "stdin", "stdout", "-l", lang, given=buf.getvalue()))


def picture(tess: str, path: Path, lang: str) -> list[str]:
    """The text of each frame of a picture (a TIFF may hold several pages)."""
    from PIL import Image, ImageSequence

    with Image.open(path) as im:
        frames = [f.copy() for f in ImageSequence.Iterator(im)]
    return [read(tess, f, lang) for f in frames]


def scanned(tess: str, path: Path, lang: str) -> list[tuple[int, str]] | None:
    """[(page number, its text)] for each page of a PDF with no text layer;
    None when every page has text of its own (the pdf add-on's to read)."""
    from PIL import Image
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise Skip("password-protected; it can't be read without the password")
    out, any_scan = [], False
    for n, page in enumerate(reader.pages, 1):
        if (page.extract_text() or "").strip():
            continue
        any_scan = True
        texts = [read(tess, Image.open(io.BytesIO(f.data)), lang) for f in page.images]
        out.append((n, "\n\n".join(t for t in texts if t)))
    return out if any_scan else None


def unreadable(path: Path, e: Exception) -> Skip:
    """Why `path` could not be read, in plain words."""
    from PIL import Image

    if isinstance(e, Skip):
        return e
    if isinstance(e, (Image.DecompressionBombWarning, Image.DecompressionBombError)):
        return Skip("a picture too big to open safely")
    if isinstance(e, (PermissionError, FileNotFoundError)):
        return Skip(f"can't be opened: {e.strerror}")
    if isinstance(e, RuntimeError):  # tesseract's own refusal
        return Skip(
            f"tesseract could not read it: {e}"
            if str(e)
            else "tesseract could not read it"
        )
    kind = "PDF" if path.suffix.lower() == ".pdf" else "picture"
    return Skip(f"damaged or cut short, so the {kind} can't be read")


def as_text(tess: str, path: Path, lang: str) -> str | None:
    """The mirror file's text; "" when there is none to write, None for a
    PDF whose every page has text of its own (the pdf add-on's to read).
    Skip, saying why, for a file that can't be read."""
    try:
        return _as_text(tess, path, lang)
    except Exception as e:  # PIL, pypdf and tesseract raise many kinds
        raise unreadable(path, e) from e


def _as_text(tess: str, path: Path, lang: str) -> str | None:
    with open(path, "rb") as f:
        head = f.read(1024)
    if not head:
        raise Skip("empty file")
    if path.suffix.lower() == ".pdf":
        if b"%PDF-" not in head:
            raise Skip("not a PDF (it does not start with %PDF)")
        pages = scanned(tess, path, lang)
        if pages is None:
            return None
    else:
        texts = picture(tess, path, lang)
        if len(texts) == 1:
            return texts[0] + "\n" if texts[0] else ""
        pages = list(enumerate(texts, 1))
    if not any(t for _, t in pages):
        return ""
    return (
        "\n\n".join(f"== page {n}\n{t}" if t else f"== page {n}" for n, t in pages)
        + "\n"
    )


def bomb():
    from PIL import Image

    return Image.DecompressionBombWarning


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


def mirror(src: Path, dst: Path, lang: str) -> int:
    try:
        import PIL  # noqa: F401
        import pypdf  # noqa: F401
    except ImportError as exc:
        print(f"refused: ocr needs {exc.name}: {INSTALL}", file=sys.stderr)
        return kernel.REFUSED
    tess = shutil.which("tesseract")
    try:
        listed = tesseract(tess, "--list-langs") if tess else ""
    except (OSError, RuntimeError):  # a broken install
        listed = ""
    have = {x.strip() for x in listed.splitlines()[1:] if x.strip()}
    if not have:
        print(f"refused: ocr needs {PROGRAM}", file=sys.stderr)
        return kernel.REFUSED
    missing = [x for x in lang.split("+") if x not in have]
    if not lang or missing:
        print(f"refused: tesseract has no language pack for {'+'.join(missing) or 'no language'}; "
              f"it has {', '.join(sorted(have - {'osd'}))}", file=sys.stderr)  # fmt: skip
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
    wrote = blank = typed = skipped = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in (*PICTURES, ".pdf"):
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if _goes_out(p, src):
            skipped += 1
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", bomb())  # too big: skipped
                text = as_text(tess, p, lang)
        except (OSError, Skip) as e:  # a damaged file, or one too big to open
            print(
                f"skipped {escaped(rel.as_posix())}: {escaped(str(e))}", file=sys.stderr
            )
            skipped += 1
            continue
        if text is None:
            typed += 1
            continue
        if not text:
            blank += 1
            continue
        write_parts(dst, rel.as_posix(), text)
        wrote += 1
    print(f"wrote {wrote} files to {dst}; {blank} with no text to read; "
          f"{typed} PDFs with text of their own, the pdf add-on's; skipped {skipped}")  # fmt: skip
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
    lang = "eng"
    if len(argv) == 7 and argv[5] == "--lang":
        lang, argv = argv[6], argv[:5]
    if (
        len(argv) == 5
        and argv[0] == "mirror"
        and argv[1] == "--from"
        and argv[3] == "--to"
    ):
        return mirror(Path(argv[2]), Path(argv[4]), lang)
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    raise SystemExit(main(sys.argv[1:]))
