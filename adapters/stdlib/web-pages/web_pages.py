"""web_pages.py: saved web pages as their readable text, with the address
they came from.

    python adapters/stdlib/web-pages/web_pages.py mirror --from FOLDER --to MIRROR [--body-only] [--data]

The kernel reads a web page as the words it shows, but a page saved from a
browser is one long line of markup, and a .mhtml file is a whole message of
parts. This writes, for each .html, .htm, .mhtml or .mht under FOLDER,
`MIRROR/<same relative path>.txt`: a first line saying where the page came
from, then the page's blocks (paragraphs, headings, list items), one
paragraph each, so an answer lands on the paragraph that says it.

    address: https://example.org/terms

The address is the first of: the `saved from url=` note a browser writes in
an .html it saves (not `about:internet`, Internet Explorer's zone marker);
an .mhtml's `Snapshot-Content-Location` or its page's `Content-Location`;
the page's canonical link; its `og:url`. A page that
says none of them gets `address: not in the file`, never a guess.

With `--body-only` a page's menus are left out: any nav, footer or aside
element, and any element whose role says navigation, contentinfo or
complementary, with everything inside it. Without it nothing is left out, so
the same folder gives the same bytes as before. A header is kept (an
article's title is often in one), and so is an element that never closes:
what the rule cannot cut cleanly stays in.

With `--data`, the data a page keeps in its own scripts is written too: a
`<script type="application/json">` (or ld+json), and an assignment in a
script, `window.RALLIES = [...]`, whose value is an array or object that
reads as JSON as written. Nothing is run: a value that isn't strict JSON is
left, and so is an empty one. Each is written beside the page's text as
`MIRROR/<same relative path>.<name>.txt` (the script's id, or the name
assigned), one record a passage, by the json-paths add-on's own `convert`,
under a first line naming it: `data: window.RALLIES, in the page's scripts`.

A page is read as UTF-8, or as the charset its own `<meta charset>` names
in its first 4,096 bytes; an .mhtml's page in the charset its part names,
else the same way. The contract every reader shares: hidden
files and folders are skipped; nothing is written inside FOLDER; the same
folder gives the same bytes; a file it can't read is skipped and counted.
Exit codes: 0 wrote at least one file, 42 nothing to read, 2 refused.
"""

from __future__ import annotations

import codecs
import email
import json
import email.policy
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[1] / "clauses"))
sys.path.insert(0, str(HERE.parents[1] / "json-paths"))
import clauses  # noqa: E402
import json_paths  # noqa: E402
import kernel  # noqa: E402

READS = (".html", ".htm", ".mhtml", ".mht")
SAVED = re.compile(r"<!--\s*saved from url=\(\d+\)(\S+?)\s*-->", re.I)
CHARSET = re.compile(rb"<meta[^>]+charset=[\"']?([A-Za-z0-9_\-]+)", re.I)
CANONICAL = (
    re.compile(r"<link[^>]+rel=[\"']?canonical[\"']?[^>]*href=[\"']([^\"']+)", re.I),
    re.compile(r"<link[^>]+href=[\"']([^\"']+)[\"'][^>]*rel=[\"']?canonical", re.I),
    re.compile(r"<meta[^>]+property=[\"']og:url[\"'][^>]*content=[\"']([^\"']+)", re.I),
    re.compile(r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]*property=[\"']og:url", re.I),
)


CHROME = ("nav", "footer", "aside")
CHROME_ROLES = ("navigation", "contentinfo", "complementary")


class Chrome(HTMLParser):
    """The spans of a page that are its menus: an element that is a nav, a
    footer or an aside, or says its role is navigation, contentinfo or
    complementary, from its start tag to its own end tag (an element of the
    same name inside it is counted, so the span ends with the right one).
    An element that never closes is not a span: its words are kept."""

    def __init__(self, page: str):
        super().__init__(convert_charrefs=False)
        self.page = page
        self.starts = [0] + [i + 1 for i, c in enumerate(page) if c == "\n"]
        self.spans: list[tuple[int, int]] = []
        self.open: list | None = None  # [tag, depth, start] of the span being read

    def _here(self) -> int:
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if self.open:
            if tag == self.open[0]:
                self.open[1] += 1
            return
        roles = (dict(attrs).get("role") or "").lower().split()
        if tag in CHROME or any(r in CHROME_ROLES for r in roles):
            self.open = [tag, 1, self._here()]

    def handle_endtag(self, tag):
        if not self.open or tag != self.open[0]:
            return
        self.open[1] -= 1
        if self.open[1] == 0:
            at = self.page.find(">", self._here())
            if at >= 0:
                self.spans.append((self.open[2], at + 1))
            self.open = None


def without_chrome(page: str) -> str:
    """The page with its menus cut out, a line break where each was."""
    p = Chrome(page)
    p.feed(page)
    p.close()
    out, at = [], 0
    for a, b in p.spans:
        out += [page[at:a], "\n"]
        at = b
    return "".join(out) + page[at:]


def decode(raw: bytes) -> str | None:
    """A saved page's text: UTF-8, or the charset its own meta tag names."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    m = CHARSET.search(raw[:4096])
    if not m:
        return None
    try:
        return raw.decode(codecs.lookup(m.group(1).decode("ascii")).name)
    except (LookupError, UnicodeDecodeError):
        return None


def mhtml(raw: bytes) -> tuple[str, str] | None:
    """An .mhtml's page and the address it says, or None. The page is read
    in the charset its part names, else as a saved .html is: Chrome names
    none on the part, only in the page's own meta tag."""
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            body = part.get_payload(decode=True) or b""
            named = part.get_content_charset()
            if named:
                try:
                    page = body.decode(codecs.lookup(named).name)
                except (LookupError, UnicodeDecodeError):
                    return None
            elif (page := decode(body)) is None:
                return None
            where = (
                msg.get("Snapshot-Content-Location")
                or part.get("Content-Location")
                or ""
            )
            return page, str(where).strip()
    return None


def address(page: str, said: str = "") -> str:
    """Where the page came from, by the first thing that says so. A
    saved-from note of `about:internet` is Internet Explorer's zone marker
    (the Mark of the Web), not an address, so it says nothing here."""
    m = SAVED.search(page[:4096])
    if m and not m.group(1).lower().startswith("about:"):
        return m.group(1)
    if said:
        return said
    for pat in CANONICAL:
        if m := pat.search(page):
            return m.group(1)
    return ""


def as_text(page: str, said: str = "", body_only: bool = False) -> str:
    where = address(page, said) or "not in the file"
    shown = without_chrome(page) if body_only else page
    blocks = [b for _, b in clauses.blocks_of_html(shown)]
    return (
        "".join(s + "\n\n" for s in [f"address: {where}", *blocks]).rstrip("\n") + "\n"
    )


#: a script, its attributes and its body; one with a src has no body to read
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
JSON_TYPE = re.compile(r"""\btype\s*=\s*["']?application/(?:ld\+)?json\b""", re.I)
SCRIPT_ID = re.compile(r"""\bid\s*=\s*["']?([\w.$-]+)""", re.I)
#: an assignment of an array or object: `window.RALLIES = [`, `const X = {`
ASSIGN = re.compile(
    r"(?:^|[;{}\s])(?:(?:const|let|var)\s+)?"
    r"([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*(?<![=!<>])=(?!=)\s*(?=[\[{])"
)


def script_data(page: str) -> list[tuple[str, str]]:
    """(name, JSON as written) for each array or object a page's own scripts
    hold that reads as JSON: a JSON script whole, named by its id, and each
    assignment's value, named by what it is assigned to. Nothing is run; a
    value that isn't strict JSON, or is empty, is left."""
    out: list[tuple[str, str]] = []
    dec = json.JSONDecoder()
    for n, m in enumerate(SCRIPT.finditer(page), 1):
        attrs, body = m.group(1), m.group(2)
        if re.search(r"\bsrc\s*=", attrs, re.I):
            continue
        if JSON_TYPE.search(attrs):
            got = SCRIPT_ID.search(attrs)
            try:
                value = json.loads(body)
            except ValueError:
                continue
            if isinstance(value, (list, dict)) and value:
                out.append((got.group(1) if got else f"script{n}", body.strip()))
            continue
        for a in ASSIGN.finditer(body):
            try:
                value, end = dec.raw_decode(body, a.end())
            except ValueError:
                continue
            if isinstance(value, (list, dict)) and value:
                out.append((a.group(1), body[a.end() : end]))
    return out


def file_name(name: str) -> str:
    return re.sub(r"[^\w.$-]", "_", name)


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


def mirror(src: Path, dst: Path, body_only: bool = False, data: bool = False) -> int:
    src, dst = src.resolve(), dst.resolve()
    if not src.is_dir():
        print(f"refused: {src} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    if clauses.inside(dst, src) or clauses.inside(src, dst):
        print("refused: the mirror and the folder can't be inside each other",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    wrote = skipped = datas = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in READS:
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        if _goes_out(p, src):
            skipped += 1
            continue
        raw = p.read_bytes()
        if p.suffix.lower() in (".mhtml", ".mht"):
            got = mhtml(raw)
        else:
            page = decode(raw)
            got = (page, "") if page is not None else None
        if got is None:
            skipped += 1
            continue
        write_parts(dst, rel.as_posix(), as_text(*got, body_only=body_only))
        wrote += 1
        if data:
            for name, value in script_data(got[0]):
                text = json_paths.convert(value.encode("utf-8"))
                if text is None:
                    continue
                head = f"data: {name}, in the page's scripts\n\n"
                write_parts(dst, f"{rel.as_posix()}.{file_name(name)}", head + text)
                datas += 1
    print(f"wrote {wrote} files to {dst}; skipped {skipped}"
          + (f"; {datas} of the pages' data" if data else ""))  # fmt: skip
    return kernel.ALIVE if wrote else kernel.ESCALATE


def main(argv: list[str]) -> int:
    flags = argv[5:]
    if (
        len(argv) >= 5
        and len(set(flags)) == len(flags)
        and set(flags) <= {"--body-only", "--data"}
        and argv[0] == "mirror"
        and argv[1] == "--from"
        and argv[3] == "--to"
    ):
        return mirror(
            Path(argv[2]), Path(argv[4]), "--body-only" in flags, "--data" in flags
        )
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
