"""box_health.py: a box's health, as a report. Python 3.9+.

    python adapters/stdlib/box-health/box_health.py --box DIR [--now TS] [--json]

    box-health: empty, nothing needs you; 214 rows hold; 3 approved, 2 waiting; every file readable; words list as last used; last out row 2026-10-20 (4 days ago)

A box that needs you is `populated`, with a row for each concern:

    box-health: populated, box needs you: 2 things, 19 files can't be read
    ## needs you
      out            no out row yet
    ## can't be read
      .png           18 files
      .json          1 file
      over 1 MB      2 of them
    ## fine
      record         3 rows hold
      approvals      0 approved, 0 waiting

What it looks at, each in a few words, in this order:

- the chain: whether every row's hash holds (`kernel.read`). A break is the
  first thing said, and nothing else is, since nothing after it can be trusted;
- approvals: how many hold under your key (the kernel's `sealed`, so the key is
  read there and nowhere here), how many suggestions wait, and any approval
  whose proof fails or whose proposal file is no longer the bytes you approved;
- files it can't read: the files in your folder the bite skips, because they
  are binary, too large, or not UTF-8 text, counted by extension, with the
  add-on that reads that kind of file if this repository has one;
- the words list: whether it is still the one the last question used;
- `out`: when the record last had an `out` row, the kernel's own look at what
  waits on you, and how long ago that was.

Hidden files and folders are not counted, the bite doesn't read them either.
It prints a report (ci/README.md, "The report contract"); `--json` gives it as
one object. `--long` is still accepted and changes nothing: every part has its
row. A chain that doesn't hold prints `box broken: ...` on stderr, no report.

It only reads, and writes nothing, not even the `out` row it reports on.
Exit codes: 0 `empty` (nothing needs you); 42 `populated` (something needs
you); 2 refused (a chain that doesn't hold, a bad command line).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import date
from pathlib import Path

STDLIB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STDLIB.parents[1]))
import kernel  # noqa: E402

#: what reads a kind of file this repository has no plain-text reader for
READERS = {
    ".pdf": "pdf", ".docx": "office", ".xlsx": "office", ".pptx": "office", ".odt": "office",
    ".ods": "office", ".eml": "mail", ".mbox": "mail", ".epub": "books",
}  # fmt: skip


NAME = "box-health"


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


def reader_for(ext: str) -> str | None:
    name = READERS.get(ext)
    if name and any(
        (STDLIB.parents[1] / "adapters" / kind / name).is_dir()
        for kind in ("stdlib", "deps")
    ):
        return name
    return None


def files_in(folder: Path) -> list[Path]:
    """A folder's files the bite looks at: every one not hidden or under a
    hidden folder."""
    return [
        p
        for p in sorted(folder.rglob("*"))
        if p.is_file()
        and not any(part.startswith(".") for part in p.relative_to(folder).parts)
    ]


def box_files(cfg: dict) -> list[Path]:
    """Every file the box's bite looks at: its pile folder's, then each
    source's where it is kept, a list's own files only, named from the folder
    they share, as the kernel reads them."""
    out = files_in(Path(cfg["pile"])) if "pile" in cfg else []
    for name, at in sorted(kernel.sources(cfg).items()):
        if not cfg["sources"][name].startswith("@"):
            out += files_in(at)
            continue
        files = kernel.listed(at)
        if files:
            root = Path(os.path.commonpath([str(f.parent) for f in files]))
            out += [
                f
                for f in sorted(files)
                if f.is_file()
                and not any(x.startswith(".") for x in f.relative_to(root).parts)
            ]
    return out


def too_large(files: list[Path]) -> int:
    """How many files the bite skips for size alone: over `kernel.MAX_FILE`.
    A reader's mirror that big is cut, not converted again."""
    return sum(1 for p in files if p.stat().st_size > kernel.MAX_FILE)


def unreadable(files: list[Path]) -> dict[str, int]:
    """Files the bite can't read, by extension: not text, too large, not UTF-8."""
    out: dict[str, int] = {}
    for p in files:
        try:
            if p.stat().st_size > kernel.MAX_FILE:
                bad = True
            else:
                raw = p.read_bytes()
                bad = b"\0" in raw[: kernel.SNIFF]
                if not bad:
                    raw.decode("utf-8")
        except UnicodeDecodeError:
            bad = True
        except OSError:
            bad = True
        if bad:
            ext = p.suffix.lower() or "(no extension)"
            out[ext] = out.get(ext, 0) + 1
    return out


def ago(then: str, today: date) -> str:
    try:
        d = date(int(then[:4]), int(then[5:7]), int(then[8:10]))
    except ValueError:
        return then
    n = (today - d).days
    return (
        f"{then[:10]} (today)"
        if n == 0
        else f"{then[:10]} ({n} day{'s' if n != 1 else ''} ago)"
        if n > 0
        else f"{then[:10]} (in the future)"
    )


def health(box: Path, today: date) -> tuple[str, list[str], list[str]]:
    """(ok | needs you | broken, what is fine, what needs you)."""
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return (
            "broken",
            [],
            [
                f"the chain doesn't hold: {breaks[0]}"
                + (f" (and {len(breaks) - 1} more)" if len(breaks) > 1 else "")
            ],
        )
    fine: list[str] = []
    needs: list[str] = []
    fine.append(
        f"{len(rows)} row{'s' if len(rows) != 1 else ''} hold{'' if len(rows) != 1 else 's'}"
    )
    good = kernel.sealed(box, rows)
    forged = [
        r["n"] for r in rows if r["kind"] == "seal" and r.get("subject") not in good
    ]
    drifted = [
        s
        for s, row in good.items()
        if kernel.standing(box, rows, s, row)[2] is not None
    ]
    waiting = kernel.waiting(box, rows)  # once a thing (CONST-V-11)
    fine.append(f"{len(good) - len(drifted)} approved, {len(waiting)} waiting")
    if forged:
        needs.append(
            f"seal row{'s' if len(forged) != 1 else ''} {forged} don't prove under your key"
        )
    if drifted:
        needs.append(
            f"{len(drifted)} approved answer{'s' if len(drifted) != 1 else ''} whose proposal file is not what you approved"
        )
    if waiting:
        needs.append(
            f"{len(waiting)} suggestion{'s' if len(waiting) != 1 else ''} waiting for you"
        )
    cfg = kernel.config(box)
    files = box_files(cfg)
    skipped = unreadable(files)
    if skipped:
        parts = []
        for ext, n in sorted(skipped.items(), key=lambda x: (-x[1], x[0])):
            r = reader_for(ext)
            parts.append(f"{n} {ext}" + (f", read by {r}" if r else ""))
        total = sum(skipped.values())
        big = too_large(files)
        needs.append(
            f"{total} file{'s' if total != 1 else ''} can't be read ({'; '.join(parts)})"
            + (f", {big} of them over {kernel.MAX_FILE // 1_000_000} MB" if big else "")
        )
    else:
        fine.append("every file readable")
    # the list the record last named: a question asked through it, or the
    # kernel's own row when the person gave the box a new one (`words`)
    last_named = next(
        (r for r in reversed(rows) if r["kind"] in ("bite", "words") and "words_sha256" in r),
        None,
    )  # fmt: skip
    if "words" in cfg:
        _, sha, why = kernel.read_words(Path(cfg["words"]), box)
        if why is not None:
            needs.append(f"the words list can't be read ({why})")
        elif last_named and last_named["words_sha256"] != sha:
            needs.append("the words list changed since the last question")
        else:
            fine.append("words list as last used")
    out = next((r for r in reversed(rows) if r["kind"] == "out"), None)
    (fine if out else needs).append(
        f"last out row {ago(out['ts'], today)}" if out else "no out row yet"
    )
    return ("needs you" if needs else "ok"), fine, needs


#: which part of the box a line of `health` is about, by how it reads
PLACES = (
    (r"\d+ files? can't be read", "files"), (r"every file", "files"),
    (r"\d+ rows? hold", "record"), (r"the chain", "record"),
    (r"seal row|\d+ approved|\d+ suggestion", "approvals"),
    (r"the words list|words list", "words list"), (r"no out row|last out row", "out"),
)  # fmt: skip


def place(line: str) -> str:
    """Which part of the box a line of `health` is about."""
    return next((w for pat, w in PLACES if re.match(pat, line)), "box")


def box_report(box: Path, state: str, fine: list[str], needs: list[str]) -> dict:
    """The report: a box that needs you is `populated`, one row for each
    concern (a file kind that can't be read gets a row of its own) and one
    for each thing that is fine; a box that is ok is `empty`, saying so."""
    if not needs:
        return report(NAME, "empty", f"nothing needs you; {'; '.join(fine)}", [])
    files = box_files(kernel.config(box))
    skipped = unreadable(files)
    unread = [
        (ext, f"{n} file{'s' if n != 1 else ''}" + (f", read by {r}" if (r := reader_for(ext)) else ""))
        for ext, n in sorted(skipped.items(), key=lambda x: (-x[1], x[0]))
    ]  # fmt: skip
    if skipped and (big := too_large(files)):
        unread.append((f"over {kernel.MAX_FILE // 1_000_000} MB", f"{big} of them"))
    asks = [(place(x), x) for x in needs if place(x) != "files"]
    ok = [(place(x), x) for x in fine]
    n = len(asks) + (1 if unread else 0)
    said = f"box needs you: {n} thing{'s' if n != 1 else ''}"
    if unread:
        said += f", {sum(skipped.values())} files can't be read"
    return report(
        NAME,
        "populated",
        said,
        [("needs you", asks), ("can't be read", unread), ("fine", ok)],
    )


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--now"):
            opts[a] = next(it, "")
        else:
            args.append(a)
    args = [a for a in args if a != "--long"]
    if not opts.get("--box") or args:
        print(__doc__.split("\n\n")[1].splitlines()[0], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    ts = opts.get("--now") or kernel.now()
    try:
        today = date(int(ts[:4]), int(ts[5:7]), int(ts[8:10]))
    except ValueError:
        print(f"refused: --now {ts!r} isn't a date, YYYY-MM-DD", file=sys.stderr)
        return kernel.REFUSED
    state, fine, needs = health(box, today)
    if state == "broken":
        print(f"box broken: {needs[0]}", file=sys.stderr)
        return kernel.REFUSED
    say(box_report(box, state, fine, needs), as_json)
    return kernel.ESCALATE if needs else kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
