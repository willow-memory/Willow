"""minutes.py: meeting minutes: who decided what and when, and which actions
are still open.

    python adapters/stdlib/minutes/minutes.py --box DIR [--open] [--json]

The lines of your minutes that record a decision or an action, in the order
they were made, as a report (ci/README.md, the report contract):

    minutes: populated, 1 decision, 1 open action, 1 closed
    ## decisions
      board/march.md:4  2026-03-02  Move the AGM to May.
    ## actions open
      board/march.md:6  2026-03-02  Ana  Send the figures  (due 2026-03-09)
    ## actions closed
      board/march.md:7  2026-03-02  (no owner)  Book the hall

`--json` prints the same report as one JSON object.

**A decision** is a line that opens with Decision, Decided, Agreed or
Resolved. **An action** opens with Action (or Action item), AI or Todo.
Bullets, numbering, bold marks and a checkbox in front are ignored, so
"- **Action:** Ana to send the figures" is read.

**Its owner** is what the line says up front: "@ana", "(Ana)", "Ana to send",
"Ana will send", or "Ana: send". A line that names no one is "(no owner)";
none is guessed. A date it says ("by 2026-03-09") is its due date.

**Open or closed.** An action is closed when its own line says done,
completed, closed or finished, or has a checked box [x]; or when a later line
(in any file, on its day or after) opens with "Done" and says the same words
as the action. Anything else is open. Nothing is chased or reminded.

A line that shouts throughout, such as a calendar's ACTION:DISPLAY, is a
machine's and is never read. A line's day is the latest date it says before any "by", "due", "before" or
"until" (a due date is not the day of the meeting), else the nearest date
written above it in its file, else the date its file is named for; a line no
day reaches is left out. `--open` shows only the open actions. It only reads. Exit codes:
0 `populated`, or `empty` (no decision or action, or with `--open` no open
one); 2 refused. Nothing here is 42: an open action is listed, not escalated.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

STDLIB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STDLIB.parents[1]))
sys.path.insert(0, str(STDLIB / "habits"))
import habits  # noqa: E402
import kernel  # noqa: E402

DECISION = re.compile(
    r"(?:decisions?|decided|agreed|resolved)\b\s*[:\-–]?\s*(.+)", re.I
)
ACTION = re.compile(r"(?:action(?: items?)?|actions|ai|todo)\b\s*[:\-–]?\s*(.+)", re.I)
DONE_LINE = re.compile(r"done\b\s*[:\-–]?\s*(.+)", re.I)
CLOSED = re.compile(r"\b(?:done|completed|closed|finished)\b", re.I)
NAME = r"([A-Z][\w'’-]*(?: [A-Z][\w'’-]*)?)"
OWNERS = (
    re.compile(r"@(\w+)\b[\s:,\-–]*(.*)"),
    re.compile(r"\(([^)]{1,30})\)[\s:,\-–]*(.*)"),
    re.compile(NAME + r" (?:to|will|should|must|can)\s+(.*)"),
    re.compile(NAME + r"\s*[:\-–]\s+(.*)"),
)
NO_OWNER = "(no owner)"
DUE = re.compile(
    r"\b(?:by|due|before|until)\b.*", re.I
)  # a due date is not the meeting's day


NAME = "minutes"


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


# differs on purpose: a due date is when an action is due, not the day of the meeting
def entries(pile: list[dict]) -> list[tuple[str, str, int, str]]:
    """(day, path, line number, text) for each line a day reaches: the latest
    date it says, else the nearest above it in its file, else its file's name."""
    out = []
    for path, rows in habits.file_lines(pile).items():
        above, filed = "", kernel.newest(path)
        for n, line in rows:
            said = kernel.newest(DUE.sub("", line))
            if said:
                above = said
            day = said or above or filed
            if day and line.strip():
                out.append((day, path, n, line.strip()))
    return out


def clean(line: str) -> tuple[str, bool]:
    """(the line without its bullet, numbering, emphasis and checkbox, whether
    the checkbox was ticked)."""
    text = re.sub(r"[*_]{1,2}", "", line)
    text = re.sub(r"^[\s>\-•#]*(?:\d+[.)]\s+)?", "", text)
    box = re.match(r"\[([ xX])\]\s*", text)
    if box:
        text = text[box.end() :]
    return text.strip(), bool(box and box.group(1) in "xX")


def owner_of(text: str) -> tuple[str, str]:
    """(who, what) of an action's text; who is NO_OWNER when it names no one."""
    for rx in OWNERS:
        m = rx.match(text)
        if m:
            return m.group(1).strip(), m.group(2).strip()
    return NO_OWNER, text


def read(pile: list[dict]) -> dict:
    """{'decisions': [...], 'open': [...], 'closed': [...]}, each a dict of day, where, who, what, due."""
    decisions, actions, dones = [], [], []
    for day, path, n, line in entries(pile):
        text, ticked = clean(line)
        if not any(c.islower() for c in text):
            continue  # a machine's line (a calendar's ACTION:DISPLAY), not yours
        where = f"{path}:{n}"
        if m := DONE_LINE.match(text):
            dones.append((day, tuple(kernel.words(m.group(1)))))
        elif m := DECISION.match(text):
            decisions.append({"day": day, "where": where, "what": m.group(1).strip()})
        elif m := ACTION.match(text):
            who, what = owner_of(m.group(1).strip())
            said = tuple(kernel.words(m.group(1)))
            due = kernel.newest(what) or ""
            actions.append(
                {
                    "day": day,
                    "where": where,
                    "who": who,
                    "what": what,
                    "due": due,
                    "closed": ticked or bool(CLOSED.search(what)),
                    "said": said,
                }  # fmt: skip
            )
    for a in actions:
        if not a["closed"] and any(d >= a["day"] and w == a["said"] for d, w in dones):
            a["closed"] = True
    return {
        "decisions": decisions,
        "open": [a for a in actions if not a["closed"]],
        "closed": [a for a in actions if a["closed"]],
    }


def dash(d: str) -> str:
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def action_row(a: dict) -> tuple[str, str]:
    due = f"  (due {dash(a['due'])})" if a["due"] else ""
    return a["where"], f"{dash(a['day'])}  {a['who']}  {a['what']}{due}"


def tally(got: dict) -> str:
    d, o, c = len(got["decisions"]), len(got["open"]), len(got["closed"])
    return f"{d} decision{'s' if d != 1 else ''}, {o} open action{'s' if o != 1 else ''}, {c} closed"


def groups_of(got: dict, only_open: bool) -> list:
    """The report's groups: decisions, actions open, actions closed; just the
    open actions for --open."""
    open_ = ("actions open", [action_row(a) for a in got["open"]])
    if only_open:
        return [open_]
    return [
        ("decisions", [(d["where"], f"{dash(d['day'])}  {d['what']}") for d in got["decisions"]]),
        open_,
        ("actions closed", [action_row(a) for a in got["closed"]]),
    ]  # fmt: skip


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a == "--box":
            opts[a] = next(it, "")
        elif a == "--open":
            opts[a] = "1"
        else:
            args.append(a)
    if not opts.get("--box") or args:
        print(__doc__.split("\n\n")[1].splitlines()[0], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    got = read(kernel.pile_of_box(kernel.config(box)))
    if not (got["decisions"] or got["open"] or got["closed"]):
        said = "no line of your folder records a decision or an action"
        say(report(NAME, "empty", said, []), as_json)
        return kernel.ALIVE
    groups = groups_of(got, "--open" in opts)
    if not any(rows for _, rows in groups):
        say(report(NAME, "empty", f"no open action ({tally(got)})", []), as_json)
        return kernel.ALIVE
    say(report(NAME, "populated", tally(got), groups), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
