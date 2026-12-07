"""ref_check.py: every reference in your files, checked. Python 3.9+.

    python adapters/stdlib/ref-check/ref_check.py --box DIR [--json]
    python adapters/stdlib/ref-check/ref_check.py --from FOLDER [--json]

Two kinds of reference, found in the text files of your folder:

    link       a Markdown link, [the trip](trips/2019.md), or a web page's
               href or src, to another file of yours
    file:line  a place written out, care/log.txt:12, as answers cite them

and each is checked: the linked file is there; the file named is there and
has that line. A link is followed from the folder its file is in; a
file:line from there, then from the top of your folder. What doesn't hold is
listed with where it's written, as a report (adapters/stdlib/ci/README.md,
the report contract), a group per kind of reference:

    ref-check: populated, 7 references checked, 2 don't hold; 1 leading out of your folder, not checked
    ## link
      notes/index.md:4     trips/2019.md: not there
    ## file:line
      letters/reply.txt:9  care/log.txt:40: past the end (31 lines)

A link to the web, an e-mail address or a place in the same page isn't a
file of yours and isn't checked; one that leads out of your folder is
counted as not checked, never followed; a file:line naming no file in your
folder may be somewhere else entirely and is left alone. The patterns are
willow-bot's own xref (onescript/ref_check.py), for one person's folder instead
of a set of repositories.

`--json` gives the same report as one JSON object. It only reads, and writes
nothing. Exit codes, the kernel's: 0 every reference holds (empty); 42 one
doesn't (populated), and waits on you; 2 refused.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

#: willow-bot's RE_LINK and RE_FILELINE, the extensions a person's files have
RE_LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
RE_HREF = re.compile(r"""(?i)\b(?:href|src)\s*=\s*["']([^"'#][^"']*)["']""")
_EXT = r"txt|md|markdown|html?|csv|tsv|ics|vcf|eml|log|json|ya?ml|org|tex|rst|py|sh|ini|conf"
RE_FILELINE = re.compile(
    r"(?<![\w/.\-])((?:[\w.\-]+/)*[\w.\-]+\.(?:" + _EXT + r")):(\d+)(?![\w:])", re.I
)
NOT_A_FILE = re.compile(r"(?i)^(?:[a-z][a-z0-9+.\-]*:|//|#)")


NAME = "ref-check"


# ── the report: the shape every report add-on prints (ci/README.md) ─────────
def report(addon: str, state: str, said: str, groups: list) -> dict:
    """A report: its state, one line said, and each group's rows (where,
    what); a group named None comes first and has no heading."""
    return {"addon": addon, "state": state, "said": said,
            "groups": [{"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
                       for g, rows in groups if rows]}  # fmt: skip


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


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(escaped(r["where"])) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {escaped(doc['said'])}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {escaped(g['name'])}")
        out += [
            f"  {escaped(r['where']):<{w}}  {escaped(r['what'])}".rstrip()
            for r in g["rows"]
        ]
    return "\n".join(out)


def say(doc: dict, as_json: bool) -> None:
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))


def text_files(pile: Path, listed: list[Path] | None = None):
    """(relative path, lines) for each text file, as the kernel reads them:
    every one under the folder, or only those a list names, from there."""
    for p in sorted(pile.rglob("*") if listed is None else listed):
        rel = p.relative_to(pile)
        if not p.is_file() or any(part.startswith(".") for part in rel.parts):
            continue
        try:
            raw = p.read_bytes()
            if len(raw) > kernel.MAX_FILE or b"\0" in raw[: kernel.SNIFF]:
                continue
            yield rel.as_posix(), raw.decode("utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue


def references(rel: str, lines: list[str]):
    """(line, kind, target, wanted line or None) for each reference."""
    html = rel.lower().endswith((".html", ".htm"))
    for n, line in enumerate(lines, 1):
        for m in (RE_HREF if html else RE_LINK).finditer(line):
            yield n, "link", m.group(1), None
        if not html:
            for m in RE_FILELINE.finditer(line):
                yield n, "file:line", m.group(1), int(m.group(2))


def inside(rel: str) -> bool:
    return not (rel == ".." or rel.startswith("../") or rel.startswith("/"))


def check(pile: Path, listed: list[Path] | None = None, name: str = "") -> dict:
    """{"broken": [(where, kind, what, why)], "held": n, "outside": n}, for
    the files of a folder, or those a list names (each reference followed
    from the folder they share, and a file there whether listed or not);
    each place named after `name/` when it is a box's source."""
    files = dict(text_files(pile, listed))
    if listed is None:
        every = {p.relative_to(pile).as_posix() for p in pile.rglob("*") if p.is_file()}
    else:
        every = {p.relative_to(pile).as_posix() for p in listed if p.is_file()}
    out = {"broken": [], "held": 0, "outside": 0}
    for rel, lines in files.items():
        here = posixpath.dirname(rel)
        for n, kind, target, want in references(rel, lines):
            where = f"{name}/{rel}:{n}" if name else f"{rel}:{n}"
            if kind == "link":
                if NOT_A_FILE.match(target):
                    continue
                path = posixpath.normpath(
                    posixpath.join(here, unquote(target.split("#")[0].split("?")[0]))
                )
                if not inside(path):
                    out["outside"] += 1
                elif (
                    path in every
                    or (pile / path).is_dir()
                    or (listed is not None and (pile / path).is_file())
                ):
                    out["held"] += 1
                else:
                    out["broken"].append((where, kind, target, "not there"))
                continue
            near = posixpath.normpath(posixpath.join(here, target))
            if listed is not None:  # a file there, listed or not
                every |= {
                    t for t in (near, target) if inside(t) and (pile / t).is_file()
                }
            found = near if near in every else target if target in every else None
            if found is None:
                continue  # may name a file somewhere else entirely
            have = len(files[found]) if found in files else None
            if have is not None and want > have:
                out["broken"].append(
                    (where, kind, f"{target}:{want}", f"past the end ({have} lines)")
                )
            else:
                out["held"] += 1
    return out


def check_box(cfg: dict) -> dict:
    """`check` for every place the box reads: its pile folder, then each
    source in name order, each place's references followed inside it."""
    out = (
        check(Path(cfg["pile"]))
        if "pile" in cfg
        else {"broken": [], "held": 0, "outside": 0}
    )
    for name, at in sorted(kernel.sources(cfg).items()):
        if cfg["sources"][name].startswith("@"):
            fs = kernel.listed(at)
            if not fs:
                continue
            root = Path(os.path.commonpath([str(f.parent) for f in fs]))
            got = check(root, fs, name)
        else:
            got = check(at, None, name)
        out["broken"] += got["broken"]
        out["held"] += got["held"]
        out["outside"] += got["outside"]
    return out


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--from"):
            opts[a] = next(it, "")
        else:
            args.append(a)
    if args or len(opts) != 1 or not next(iter(opts.values()), ""):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    if "--box" in opts:
        box = Path(opts["--box"])
        if not (box / "kernel.json").exists():
            print("refused: not a kernel box; init first", file=sys.stderr)
            return kernel.REFUSED
        got = check_box(kernel.config(box))
    else:
        pile = Path(opts["--from"])
        if not pile.is_dir():
            print(f"refused: {pile} isn't a folder", file=sys.stderr)
            return kernel.REFUSED
        got = check(pile)
    broken = got["broken"]
    total = got["held"] + len(broken)
    outside = (
        f"; {got['outside']} leading out of your folder, not checked"
        if got["outside"]
        else ""
    )
    said = (f"{total} reference{'s' if total != 1 else ''} checked, "
            f"{len(broken)} {'don' if len(broken) != 1 else 'doesn'}'t hold{outside}")  # fmt: skip
    groups = [(kind, [(where, f"{what}: {why}") for where, k, what, why in broken if k == kind])
              for kind in ("link", "file:line")]  # fmt: skip
    state = "populated" if broken else "empty"
    say(report(NAME, state, said, groups), as_json)
    return kernel.ESCALATE if broken else kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
