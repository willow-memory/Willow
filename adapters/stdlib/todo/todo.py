"""todo.py: the things you wrote down to do, across your folder, oldest first.

    python adapters/stdlib/todo/todo.py --box DIR [--json]

Every line that marks something to do: `TODO`, `FIXME`, `- [ ]`, "need to",
"don't forget", "remember to". Oldest first, by the kernel's own date for the
passage the line is in (its `dates`: the latest date in the passage, its
file's name, or the log heading above it); undated ones last, by file.

A mark counts as it is written to mark something. TODO and FIXME count in
capitals, and not as a file's name: "the todo add-on" and TODO.md are prose
about one. "need to" counts where a thing to do is said: opening a line or
a sentence ("Sold the van. Need to call the insurer."), or after I or we;
"the file does not need to fit in memory" is not something to do. An open
checkbox counts unless it opens with a template's blank (`- [ ] {item}`):
a form not yet filled in is nothing to do.

A mark inside quotation marks is someone's words quoted, not a thing to do:
`- **The ask.** "I still need to sign the py stuff"` in a session's notes,
or `"need to", "remember to"` in a page about this report. Inside is an odd
number of quotation marks (" “ ”) before it on its line, or none before and
an odd number after (a quote that opened on a line above). A line that
opens with who said it and a colon, then the quote, still counts: `Mum:
"don't forget the bins"` is a thing to do that someone told you. An open
checkbox opens its line, so it is never inside a quote.

    todo: populated, 3 lines marked to do, the oldest from 2021-04-02
      memos/2021-04-02.txt:3       2021-04-02  Need to call Mesa Mutual and take it off the policy.
      notes/todo_2024-09-09.txt:2  2024-09-09  - Q3 estimate by 15th
    ## undated
      README.md:40                 TODO: fix the install step

It prints a report, as every report add-on does (adapters/stdlib/ci/README.md,
the report contract), and `--json` gives the same report as one JSON object:
each row the file and line, then the date and the line (cut to 120
characters); the undated ones under their own heading.

The oldest open item is often the one that matters: a thing said once and
never done doesn't get newer.

A date no calendar has (1984-06-31) is no date to the kernel, so its line is
never ordered as if it were one: it's dated by the nearest real date above
it, or listed as undated.

It only reads. Exit codes, the kernel's: 0 found some (populated) or none
(empty); 2 refused.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "todo"

MARK = re.compile(
    # TODO and FIXME as they are written, in capitals: "the todo add-on" is
    # prose about one, and TODO.md is a file's name
    r"\bTODO\b(?!\.\w)|\bFIXME\b"
    # an open checkbox, unless what it opens with is a template's blank,
    # {item}: that is a form not yet filled in, not a thing to do
    r"|(?i:^\s*[-*]\s*\[ \](?!\s*\{[^{}]*\}))"
    # "need to" where a thing to do is said: opening a line or a sentence, or
    # after I or we. "it does not need to fit in memory" is not one
    r"|(?i:(?:^\s*(?:[-*>]\s+)?|[.!?:;]\s+|\b(?:I|we)\s+(?:still\s+|also\s+|really\s+)?)"
    r"need to\b)"
    r"|(?i:\bdon'?t forget\b|\bremember to\b)"
)


#: a quotation mark, straight or curly
QUOTE = re.compile(r'["“”]')
#: a line that opens with who said it, a colon, then their words in quotes:
#: one to three capitalized words, as who-said reads a speaker
TOLD = re.compile(
    r"^\s*(?:[-*>]\s+)?[A-Z][\w'’.-]*(?:\s+[A-Z][\w'’.-]*){0,2}\s*:\s*[\"“]"
)


def quoted(line: str, at: int) -> bool:
    """Whether the mark at `at` is inside quotation marks on its line: an
    odd number before it, or none before and an odd number after."""
    before = len(QUOTE.findall(line, 0, at))
    if before:
        return before % 2 == 1
    return len(QUOTE.findall(line, at)) % 2 == 1


def counts(line: str) -> bool:
    """Whether a line marks something to do: a mark outside quotation marks,
    or any mark on a line that opens with who told you it. An open checkbox
    opens its line, so it is never inside a quote, even when the words after
    it open one that runs on to the next line."""
    marks = list(MARK.finditer(line))
    if not marks:
        return False
    return bool(TOLD.match(line)) or any(
        "[ ]" in m.group(0) or not quoted(line, m.start()) for m in marks
    )


def todos(pile: list[dict]) -> list[tuple[str, str, str]]:
    out = []
    # a passage is dated by its own file alone (`kernel.dates`), so only the
    # files that hold a marked line are read for dates: the rest say nothing
    marked = {c["path"] for c in pile
              if any(counts(line) for line in c["text"].splitlines())}  # fmt: skip
    pile = [c for c in pile if c["path"] in marked]
    for c, d in zip(pile, kernel.dates(pile)):
        when = f"{str(d)[:4]}-{str(d)[4:6]}-{str(d)[6:]}" if d else "undated"
        for i, line in enumerate(c["text"].splitlines()):
            if counts(line):
                out.append((when, f"{c['path']}:{c['line'] + i}", line.strip()))
    return sorted(out)  # "undated" sorts after every YYYY-MM-DD, so undated come last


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


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if len(argv) != 2 or argv[0] != "--box":
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(argv[1])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    hits = todos(kernel.pile_of_box(kernel.config(box)))
    if not hits:
        say(
            report(NAME, "empty", "nothing in your folder is marked to do", []), as_json
        )
        return kernel.ALIVE
    real = [h for h in hits if h[0] != "undated"]
    dated = [(place, f"{when}  {line[:120]}") for when, place, line in real]
    undated = [(place, line[:120]) for when, place, line in hits if when == "undated"]
    said = f"{len(hits)} line{'s' if len(hits) != 1 else ''} marked to do, " + (
        f"the oldest from {real[0][0]}" if real else "none dated"
    )
    groups = [(None, dated), ("undated", undated)]
    say(report(NAME, "populated", said, groups), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
