"""hosted_by.py: which club or group put on an event on record, in a member's
own word. Python 3.9+.

    python adapters/stdlib/hosted-by/hosted_by.py link --box DIR --to FOLDER --event TEXT --group NAME --by WHO [--kind WORD] [--at WHERE]... [--now TS]
    python adapters/stdlib/hosted-by/hosted_by.py list --box DIR [--group NAME] [--json]

A box knows an event by its record: a `title:` line, and a year or a date on
a line whose name says it is one (`year: 2007`, `date_rally: 2007-08`,
`date_start: 2019-03-15`), as the json-paths reader writes a rally, a
reunion or a show. Which club put it on is often nowhere in the files, or
only a guess; the people who were there know. `link` keeps what one of them
says, as a file of their own in `--to`, their folder:

    link --box nasa --to sweetpea --event "Camp Scoot 2007" --group Pharaohs \\
         --by SweetPea --kind rally
    wrote sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:
      Camp Scoot 2007 was a Pharaohs rally, said by SweetPea on 2026-12-08.

The file's first line says it in a sentence, so a question finds it; the
lines under it (`group:`, `event:`, `when:`, `on record:`, `said_by:`,
`said_on:`) say it for `list`. The words of `--event` must all be in one
record's title and year. When they fit more than one, the one whose title
is the words exactly is it; when that still leaves several, none is chosen:
each is listed with where it is, and `--at WHERE` names the one (or, given
more than once, the records that are one event told twice). An event not on
record is refused: say it in the box first. A member's word is never
written over: saying an event was another group's, when they said it was
one already, is refused with the file that says so, theirs to delete.

The folder is the member's own words, like memoir's: their box reads it
like any other, and what they say travels to anyone else only as a sealed
answer, by their own seal.

`list` reads every link the box holds, the ones `link` wrote and any record
with a `group:` or `club:` line, an `event:` or `rally:` line and a
`said_by:` line, and gives each group's events in order:

    hosted-by: populated, 4 links, 2 groups, 1 event said two ways
    ## Atomic SC
      sweetpea/2004-08 Camp Scoot -- Atomic SC (SweetPea).txt:1  2004-08  Camp Scoot, said by SweetPea on 2026-12-08
    ## said two ways
      ...

An event two members gave to different groups is listed under each, and
again under "said two ways", both kept, neither chosen.

Writes only in `--to`, a folder that must be there; reads the box's files.
Exit codes, the kernel's: 0 a link written, or a list (`populated`, or
`empty` when the box holds no link); 2 refused.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "hosted-by"
USAGE = (
    "usage: hosted_by.py link --box DIR --to FOLDER --event TEXT --group NAME "
    "--by WHO [--kind WORD] [--at WHERE]... [--now TS]\n"
    "       hosted_by.py list --box DIR [--group NAME] [--json]"
)
#: a line of a record: its name, a colon, its value
FIELD = re.compile(r"^([A-Za-z_][\w.\[\]-]*):\s*(.*)$")
#: a name that says the value is when it was: date, date_rally, start_date
DATE_NAME = re.compile(r"(?i)(?:^|[._])(?:date|start|when)(?:$|[._])")
WHEN = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$")
#: what a file name may not hold, on any system the folder is copied to
UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
#: what a word given on the command line may not hold: it goes in a file
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
#: a title's year at its end: "Camp Scoot - 2003"
TAIL = re.compile(r"\s*[-–]\s*\d{4}$")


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


# ── reading the box ─────────────────────────────────────────────────────────
def records(cfg: dict) -> list[dict]:
    """Every record the box reads: a passage's lines as name: value, with
    where it starts; a source's paths under its name."""
    got: list[dict] = []
    if "pile" in cfg:
        got += kernel.chunks(Path(cfg["pile"]))
    for name, at in sorted(kernel.sources(cfg).items()):
        read = (
            kernel.list_chunks(at)
            if cfg["sources"][name].startswith("@")
            else kernel.chunks(at)
        )
        got += [{**c, "path": f"{name}/{c['path']}"} for c in read]
    out = []
    for c in got:
        fields: dict[str, str] = {}
        for line in c["text"].splitlines():
            if (m := FIELD.match(line.strip())) and m.group(2).strip():
                fields.setdefault(m.group(1).split(".")[-1].lower(), m.group(2).strip())
        if fields:
            out.append({"where": f"{c['path']}:{c['line']}", "fields": fields,
                        "first": c["text"].splitlines()[0].strip()})  # fmt: skip
    return sorted(out, key=lambda r: r["where"])


def when_of(fields: dict) -> str:
    """When a record says it was, as YYYY, YYYY-MM or YYYY-MM-DD; '' if it
    doesn't say."""
    dated = [v for k, v in fields.items() if DATE_NAME.search(k)]
    for v in [*dated, fields.get("year", "")]:
        m = WHEN.match(v.strip().strip("\"'"))
        if m and (m.group(2) is None or 1 <= int(m.group(2)) <= 12):
            return m.group(0)
    return ""


def events(recs: list[dict]) -> list[dict]:
    """Each record with a title and a when: an event a link can name."""
    out = []
    for r in recs:
        title, when = r["fields"].get("title", ""), when_of(r["fields"])
        if title and when:
            out.append({"where": r["where"], "title": title, "when": when})
    return out


def bare(title: str, year: str) -> list[str]:
    """A title's words without its year: "Camp Scoot - 2003" is Camp Scoot."""
    return [w for w in kernel.words(title) if w != year]


def which(text: str, evs: list[dict]) -> list[dict]:
    """The events the words name: all of them in a title and its year; the
    title that is the words exactly, when one is."""
    said = kernel.words(text)
    fits = [
        e
        for e in evs
        if said and set(said) <= set(kernel.words(e["title"])) | {e["when"][:4]}
    ]
    exact = [
        e
        for e in fits
        if bare(e["title"], e["when"][:4]) == [w for w in said if w != e["when"][:4]]
    ]
    return exact or fits


def links(recs: list[dict]) -> list[dict]:
    """Every link the box holds: a group, an event and who said it."""
    out = []
    for r in recs:
        f = r["fields"]
        group, event = f.get("group") or f.get("club"), f.get("event") or f.get("rally")
        if group and event and f.get("said_by"):
            out.append({"where": r["where"], "group": group, "event": event,
                        "when": f.get("when", ""), "by": f["said_by"],
                        "on": f.get("said_on", "")})  # fmt: skip
    return out


# ── link ────────────────────────────────────────────────────────────────────
def link(box: Path, o: dict, ats: list[str]) -> int:
    folder = Path(o["--to"])
    if not folder.is_dir():
        return refuse(f"{folder} isn't a folder; make it first, it's the member's own")
    for k in ("--event", "--group", "--by", "--kind"):
        if k in o and (not o[k].strip() or CONTROL.search(o[k])):
            return refuse(f"{k} needs words on one line")
    evs = events(records(kernel.config(box)))
    if ats:
        picked = [e for e in evs if e["where"] in ats]
        if len(picked) != len(set(ats)):
            gone = sorted(set(ats) - {e["where"] for e in picked})
            return refuse(f"no event on record at {gone[0]}")
    else:
        picked = which(o["--event"], evs)
    if not picked:
        return refuse(f"no event on record is {o['--event']}; say it in the box first")
    if not ats and len(picked) > 1:
        lines = "\n".join(
            f"  {escaped(e['where'])}  {escaped(e['title'])} ({e['when']})"
            for e in picked
        )
        return refuse(f"{len(picked)} events on record fit {o['--event']}; "
                      f"name the one with --at WHERE:\n{lines}")  # fmt: skip
    head = picked[0]
    title, when = head["title"], max(e["when"] for e in picked)
    name = TAIL.sub("", title).strip()
    group, by, kind = (
        o["--group"].strip(),
        o["--by"].strip(),
        o.get("--kind", "event").strip(),
    )
    ts = o.get("--now") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    day = ts[:10]
    mine = [x for x in links(records(kernel.config(box)))
            if x["by"].casefold() == by.casefold()
            and x["event"].casefold() == name.casefold() and x["when"] == when]  # fmt: skip
    for x in mine:
        if x["group"].casefold() == group.casefold():
            return refuse(f"{by} said so already, at {x['where']}")
        return refuse(f"{by} said {name} {when} was {x['group']}'s, at {x['where']}; "
                      "delete that file first to say otherwise")  # fmt: skip
    a = "an" if group[:1].lower() in "aeiou" else "a"
    sentence = f"{name} {when[:4]} was {a} {group} {kind}, said by {by} on {day}."
    body = [sentence, f"group: {group}", f"event: {name}", f"when: {when}",
            *[f"on record: {e['where']}" for e in picked],
            f"said_by: {by}", f"said_on: {day}"]  # fmt: skip
    file = folder / UNSAFE.sub("-", f"{when} {name} -- {group} ({by}).txt")
    if file.exists():
        return refuse(
            f"{file} is there already; it is the member's, never written over"
        )
    file.write_text("\n".join(body) + "\n", encoding="utf-8")
    print(f"wrote {escaped(str(file))}:\n  {escaped(sentence)}")
    return kernel.ALIVE


# ── list ────────────────────────────────────────────────────────────────────
def listed(box: Path, only: str | None) -> dict:
    got = links(records(kernel.config(box)))
    if only:
        got = [x for x in got if x["group"].casefold() == only.casefold()]
    if not got:
        said = f"no link to {only}" if only else "no link in the box"
        return report(NAME, "empty", said + "; hosted_by.py link says one", [])
    order = sorted(got, key=lambda x: (x["when"], x["event"].casefold(), x["where"]))
    groups: dict[str, list] = {}
    names: dict[str, str] = {}
    for x in order:
        k = x["group"].casefold()
        names.setdefault(k, x["group"])
        on = f" on {x['on']}" if x["on"] else ""
        groups.setdefault(k, []).append(
            (
                x["where"],
                f"{x['when'] or 'undated'}  {x['event']}, said by {x['by']}{on}",
            )
        )
    by_event: dict[tuple, list] = {}
    for x in order:
        by_event.setdefault((x["event"].casefold(), x["when"]), []).append(x)
    two = [
        xs for xs in by_event.values() if len({x["group"].casefold() for x in xs}) > 1
    ]
    clash = [(x["where"], f"{x['when'] or 'undated'}  {x['event']}: {x['group']}, said by {x['by']}")
             for xs in two for x in xs]  # fmt: skip
    n, g, c = len(got), len(groups), len(two)
    said = (f"{n} link{'s' if n != 1 else ''}, {g} group{'s' if g != 1 else ''}, "
            f"{c} event{'s' if c != 1 else ''} said two ways")  # fmt: skip
    rows = [(names[k], groups[k]) for k in sorted(groups)]
    return report(NAME, "populated", said, [*rows, ("said two ways", clash)])


def refuse(why: str) -> int:
    lines = "\n".join(escaped(ln) for ln in why.split("\n"))
    print(f"refused: {lines}", file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    verb, rest = (argv[0], argv[1:]) if argv else ("", [])
    takes = {"link": {"--box", "--to", "--event", "--group", "--by", "--kind", "--at", "--now"},
             "list": {"--box", "--group"}}.get(verb)  # fmt: skip
    o: dict[str, str] = {}
    ats: list[str] = []
    it = iter(rest)
    for a in it:
        v = next(it, None)
        if takes is None or a not in takes or v is None or (a in o and a != "--at"):
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
        if a == "--at":
            ats.append(v)
        else:
            o[a] = v
    need = {"--box"} | (
        {"--to", "--event", "--group", "--by"} if verb == "link" else set()
    )
    if takes is None or not need <= set(o) or (as_json and verb == "link"):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    box = Path(o["--box"])
    if not (box / "kernel.json").exists():
        return refuse("not a kernel box; init first")
    if verb == "link":
        return link(box, o, ats)
    say(listed(box, o.get("--group")), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
