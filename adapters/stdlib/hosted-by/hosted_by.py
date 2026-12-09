"""hosted_by.py: which club or group put on an event on record, in a member's
own word. Python 3.9+.

    python adapters/stdlib/hosted-by/hosted_by.py link --box DIR --to FOLDER --event TEXT --group NAME --by WHO [--kind WORD] [--at WHERE]... [--series [--years Y[-Y]]] [--now TS]
    python adapters/stdlib/hosted-by/hosted_by.py seed --box DIR --to FOLDER --groups FILE [--kind WORD] [--now TS]
    python adapters/stdlib/hosted-by/hosted_by.py list --box DIR [--group NAME] [--json]
    python adapters/stdlib/hosted-by/hosted_by.py series --box DIR [--kind WORD] [--waiting] [--json]

A box knows an event by its record: a `title:` line, and a year or a date on
a line whose name says it is one (`year: 2007`, `date_rally: 2007-08`,
`date_start: 2019-03-15`), as the json-paths reader writes a rally, a
reunion or a show. Which club put it on is often nowhere in the files, or
only a guess; the people who were there know. `link` keeps what one of them
says, as a file of their own in `--to`, their folder, kept apart from what
the box reads (never its pile or a source) and brought in like any of their
files:

    link --box nasa --to sweetpea --event "Camp Scoot 2007" --group Pharaohs \\
         --by SweetPea --kind rally
    wrote sweetpea/2007-08 SweetPea 0a0033f540.txt:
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
one already, is refused with the file that says so, theirs to delete,
whether or not their box has read the folder yet.

The folder is the member's own words, like memoir's: their box reads it
like any other, and what they say travels to anyone else only as a sealed
answer, by their own seal.

`list` reads every link the box holds, the ones `link` wrote and any record
with a `group:` or `club:` line, an `event:` or `rally:` line and a
`said_by:` line, and gives each group's events in order:

    hosted-by: populated, 4 links, 2 groups, 1 event said two ways
    ## Atomic SC
      sweetpea/2004-08 SweetPea 415cc594da.txt:1  2004-08  Camp Scoot, said by SweetPea on 2026-12-08
    ## said two ways
      ...

An event two members gave to different groups is listed under each, and
again under "said two ways", both kept, neither chosen.

`link --series` links every event of one series, the same title year after
year ("Slaughterhouse X - 2004", "Slaughterhouse 2002"), a file each;
`--years 2006-2012` only those years. An event of it the member gave to
another group is left, and said. `series` lists each series and which of
its events have a group, the most events first; `--waiting` only the ones
with none, what is left for members to say. `--kind rally` drops that word
from a series' name, as numbers, ordinals, numerals and "annual",
"anniversary" and "year" are.

`seed` reads a groups list (one group a line, its other names after ` = `,
`#` a note) and links each event whose title holds a group's name, word for
word, to it: `from: its name` in place of `said_by:`, and "by its name" in
the sentence, so no one's word is claimed for it. An event already linked to
that group is passed by; running it again writes only what is new.

Writes only in `--to`, a folder that must be there; reads the box's files.
Exit codes, the kernel's: 0 a link written (of a series, one at least), a
seed, or a list (`populated`, or `empty` when the box holds no link or no
series); 2 refused.
"""

from __future__ import annotations

import hashlib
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
    "--by WHO [--kind WORD] [--at WHERE]... [--series [--years Y[-Y]]] [--now TS]\n"
    "       hosted_by.py seed --box DIR --to FOLDER --groups FILE [--kind WORD] [--now TS]\n"
    "       hosted_by.py list --box DIR [--group NAME] [--json]\n"
    "       hosted_by.py series --box DIR [--kind WORD] [--waiting] [--json]"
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
#: what a series' titles differ by from year to year: a number, an ordinal,
#: a numeral (I to XXXIX), and these words
NTH = re.compile(r"^\d+(?:st|nd|rd|th)?$")
ROMAN = re.compile(r"^(?=[ivx])x{0,3}(?:ix|iv|v?i{0,3})$")
YEARLY = frozenset("annual anniversary year yearly".split())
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
                        "lines": [ln.strip() for ln in c["text"].splitlines()]})  # fmt: skip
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
    """Every link the box holds: a group, an event, and who said it or what
    it was read from."""
    out = []
    for r in recs:
        f = r["fields"]
        group, event = f.get("group") or f.get("club"), f.get("event") or f.get("rally")
        if group and event and (f.get("said_by") or f.get("from")):
            on = [ln[len("on record:"):].strip() for ln in r["lines"]
                  if ln.startswith("on record:")]  # fmt: skip
            out.append({"where": r["where"], "group": group, "event": event,
                        "when": f.get("when", ""), "by": f.get("said_by", ""),
                        "from": f.get("from", ""), "on": f.get("said_on", ""),
                        "record": on})  # fmt: skip
    return out


def whose(x: dict) -> str:
    """Who said a link, or what it was read from."""
    if x["by"]:
        return f"said by {x['by']}" + (f" on {x['on']}" if x["on"] else "")
    return f"from {x['from']}"


def series_of(title: str, kind: str = "") -> str:
    """A title as its series: without its year, its number or ordinal, its
    numeral and the words a year changes ("Slaughterhouse X - 2004" and
    "Slaughterhouse 2002" are one series, slaughterhouse)."""
    drop = YEARLY | set(kernel.words(kind))
    ws = kernel.words(TAIL.sub("", title))
    return " ".join(w for w in ws if not (NTH.match(w) or ROMAN.match(w) or w in drop))


def file_name(when: str, name: str, group: str, who: str) -> str:
    """A link's file name: its date, who said it, and a fingerprint of what
    it says, never its words, so a name like "Secret Society" isn't taken
    for a key's file on the way in (gather leaves those out)."""
    h = hashlib.sha256(
        f"{name}\n{group}\n{when}\n{who}".casefold().encode()
    ).hexdigest()
    return UNSAFE.sub("-", f"{when} {who} {h[:10]}.txt")


def write_link(folder: Path, picked: list[dict], group: str, kind: str,
               day: str, by: str = "", source: str = "") -> str:  # fmt: skip
    """One link's file, for the event the records are: where it went and
    what it says ('' when the file is there already)."""
    title, when = picked[0]["title"], max(e["when"] for e in picked)
    name = TAIL.sub("", title).strip()
    year = "" if when[:4] in kernel.words(name) else f" {when[:4]}"
    a = "an" if group[:1].lower() in "aeiou" else "a"
    who = f"said by {by} on {day}" if by else f"by {source}"
    sentence = f"{name}{year} was {a} {group} {kind}, {who}."
    tail = [f"said_by: {by}", f"said_on: {day}"] if by else [f"from: {source}"]
    body = [sentence, f"group: {group}", f"event: {name}", f"when: {when}",
            *[f"on record: {e['where']}" for e in picked], *tail]  # fmt: skip
    file = folder / file_name(when, name, group, by or source)
    if file.exists():
        return ""
    file.write_text("\n".join(body) + "\n", encoding="utf-8")
    return f"{escaped(str(file))}:\n  {escaped(sentence)}"


def today(o: dict) -> str:
    ts = o.get("--now") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ts[:10]


def folder_of(o: dict) -> Path | None:
    folder = Path(o["--to"])
    return folder if folder.is_dir() else None


def read_by(cfg: dict, folder: Path) -> bool:
    """Whether the box reads the folder: its pile or a source holds it, or
    it holds them. A box's files are never written to; the member's links
    are kept apart, and come in as any of their files do."""
    here = folder.resolve()
    reads = [Path(cfg["pile"])] if "pile" in cfg else []
    reads += list(kernel.sources(cfg).values())
    for r in reads:
        r = r.resolve()
        if here == r or r in here.parents or here in r.parents:
            return True
    return False


def own(folder: Path) -> list[dict]:
    """The links already in the member's folder, read there, so their word
    is never written over before their box has read it."""
    got = []
    for f in sorted(folder.glob("*.txt")):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        chunk = {"path": f"{folder.name}/{f.name}", "line": 1, "text": text}
        got.append(chunk)
    recs = []
    for c in got:
        fields: dict[str, str] = {}
        for line in c["text"].splitlines():
            if (m := FIELD.match(line.strip())) and m.group(2).strip():
                fields.setdefault(m.group(1).split(".")[-1].lower(), m.group(2).strip())
        recs.append({"where": f"{c['path']}:1", "fields": fields,
                     "lines": [ln.strip() for ln in c["text"].splitlines()]})  # fmt: skip
    return links(recs)


# ── link ────────────────────────────────────────────────────────────────────
def link(box: Path, o: dict, ats: list[str]) -> int:
    folder = folder_of(o)
    if folder is None:
        return refuse(
            f"{o['--to']} isn't a folder; make it first, it's the member's own"
        )
    for k in ("--event", "--group", "--by", "--kind"):
        if k in o and (not o[k].strip() or CONTROL.search(o[k])):
            return refuse(f"{k} needs words on one line")
    if ("--series" in o or "--years" in o) and ats:
        return refuse("--series names every year of it; --at names records")
    cfg = kernel.config(box)
    if read_by(cfg, folder):
        return refuse(f"{o['--to']} is what the box reads, and a box's files are "
                      "never written to: keep links in a folder apart, and bring it in")  # fmt: skip
    recs = records(cfg)
    evs = events(recs)
    known = links(recs) + own(folder)
    group, by = o["--group"].strip(), o["--by"].strip()
    kind, day = o.get("--kind", "event").strip(), today(o)
    if "--series" in o or "--years" in o:
        return link_series(folder, o, evs, known, group, by, kind, day)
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
                      f"name the one with --at WHERE, or all its years with --series:\n{lines}")  # fmt: skip
    said = theirs(known, picked, by)
    if said:
        return refuse(said["said"] if said["group"].casefold() != group.casefold()
                      else f"{by} said so already, at {said['where']}")  # fmt: skip
    sentence = write_link(folder, picked, group, kind, day, by=by)
    if not sentence:
        return refuse(
            "that link's file is there already; it is the member's, never written over"
        )
    print(f"wrote {sentence}")
    return kernel.ALIVE


def theirs(got: list[dict], picked: list[dict], by: str):
    """The link this member already made to these records, if any: a
    refusal's words when it names another group."""
    at = {e["where"] for e in picked}
    name = TAIL.sub("", picked[0]["title"]).strip().casefold()
    when = max(e["when"] for e in picked)
    for x in got:
        if x["by"].casefold() != by.casefold():
            continue
        if at & set(x["record"]) or (x["event"].casefold(), x["when"]) == (name, when):
            return {**x, "said": f"{by} said {x['event']} {x['when']} was "
                    f"{x['group']}'s, at {x['where']}; delete that file first to say otherwise"}  # fmt: skip
    return None


def link_series(folder, o, evs, got, group, by, kind, day) -> int:
    core = series_of(o["--event"], kind)
    span = o.get("--years", "")
    m = re.match(r"^(\d{4})(?:-(\d{4}))?$", span) if span else None
    if span and not m:
        return refuse("--years is a year, or two with a dash: 2006-2012")
    lo, hi = (m.group(1), m.group(2) or m.group(1)) if m else ("0000", "9999")
    ones = sorted((e for e in evs if core and series_of(e["title"], kind) == core
                   and lo <= e["when"][:4] <= hi), key=lambda e: (e["when"], e["where"]))  # fmt: skip
    if not ones:
        return refuse(f"no event on record is in the series {o['--event']}"
                      + (f", {span}" if span else ""))  # fmt: skip
    wrote, left = 0, []
    for e in ones:
        said = theirs(got, [e], by)
        if said and said["group"].casefold() != group.casefold():
            left.append(f"  {e['when']}  left: {said['said']}")
            continue
        sentence = "" if said else write_link(folder, [e], group, kind, day, by=by)
        if sentence:
            wrote += 1
            print(f"wrote {sentence}")
        else:
            left.append(f"  {e['when']}  {e['title']}: said so already")
    for ln in left:
        print(escaped(ln))
    print(f"{wrote} of {len(ones)} in the series written")
    return kernel.ALIVE if wrote else kernel.REFUSED


# ── seed ────────────────────────────────────────────────────────────────────
def groups_of(text: str) -> list[list[str]]:
    """A groups list: one group a line, its other names after ' = ';
    '#' starts a note."""
    out = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        names = [n.strip() for n in line.split("=") if n.strip()]
        if names:
            out.append(names)
    return out


def named(title: str, names: list[str]) -> bool:
    """Whether a title holds one of a group's names, word for word."""
    ws = kernel.words(title)
    for n in names:
        nw = kernel.words(n)
        if nw and any(ws[i : i + len(nw)] == nw for i in range(len(ws))):
            return True
    return False


def seed(box: Path, o: dict) -> int:
    folder = folder_of(o)
    if folder is None:
        return refuse(f"{o['--to']} isn't a folder; make it first")
    try:
        groups = groups_of(Path(o["--groups"]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        return refuse(f"can't read {o['--groups']}: {e}")
    if not groups:
        return refuse(f"{o['--groups']} names no group")
    cfg = kernel.config(box)
    if read_by(cfg, folder):
        return refuse(f"{o['--to']} is what the box reads, and a box's files are "
                      "never written to: seed a folder apart, and bring it in")  # fmt: skip
    recs = records(cfg)
    got = links(recs) + own(folder)
    linked = {(r, x["group"].casefold()) for x in got for r in x["record"]}
    kind = o.get("--kind", "event").strip()
    wrote, there = 0, 0
    for e in events(recs):
        for names in groups:
            if not named(e["title"], names):
                continue
            if (e["where"], names[0].casefold()) in linked:
                there += 1
                continue
            if write_link(folder, [e], names[0], kind, today(o), source="its name"):
                wrote += 1
            else:
                there += 1
    print(f"seeded {wrote} link{'s' if wrote != 1 else ''} from events' names "
          f"into {escaped(str(folder))}; {there} there already")  # fmt: skip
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
        groups.setdefault(k, []).append(
            (x["where"], f"{x['when'] or 'undated'}  {x['event']}, {whose(x)}")
        )
    by_event: dict[tuple, list] = {}
    for x in order:
        by_event.setdefault((x["event"].casefold(), x["when"]), []).append(x)
    two = [
        xs for xs in by_event.values() if len({x["group"].casefold() for x in xs}) > 1
    ]
    clash = [(x["where"], f"{x['when'] or 'undated'}  {x['event']}: {x['group']}, {whose(x)}")
             for xs in two for x in xs]  # fmt: skip
    n, g, c = len(got), len(groups), len(two)
    said = (f"{n} link{'s' if n != 1 else ''}, {g} group{'s' if g != 1 else ''}, "
            f"{c} event{'s' if c != 1 else ''} said two ways")  # fmt: skip
    rows = [(names[k], groups[k]) for k in sorted(groups)]
    return report(NAME, "populated", said, [*rows, ("said two ways", clash)])


# ── series ──────────────────────────────────────────────────────────────────
def serieses(box: Path, kind: str, waiting: bool) -> dict:
    recs = records(kernel.config(box))
    evs, got = events(recs), links(recs)
    by_rec: dict[str, list] = {}
    for x in got:
        for r in x["record"]:
            by_rec.setdefault(r, []).append(x)
    runs: dict[str, list] = {}
    for e in evs:
        if core := series_of(e["title"], kind):
            runs.setdefault(core, []).append(e)
    runs = {k: sorted(v, key=lambda e: (e["when"], e["where"]))
            for k, v in runs.items() if len(v) > 1}  # fmt: skip
    if not runs:
        return report(NAME, "empty", "no event on record more than once", [])
    out, with_club, events_in = [], 0, 0
    for core, ones in sorted(runs.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        rows, have = [], 0
        for e in ones:
            xs = by_rec.get(e["where"], [])
            have += bool(xs)
            club = "; ".join(f"{x['group']} ({whose(x)})" for x in xs) or "no group yet"
            rows.append((e["where"], f"{e['when']}  {e['title']}: {club}"))
        events_in += len(ones)
        with_club += have
        if waiting and have:
            continue
        years = f"{ones[0]['when'][:4]} to {ones[-1]['when'][:4]}"
        out.append((f"{core}: {len(ones)} events, {years}, {have} with a group", rows))
    said = (f"{len(runs)} series, {events_in} events, {with_club} with a group"
            + (f"; {len(out)} with none" if waiting else ""))  # fmt: skip
    return report(NAME, "populated", said, out)


def refuse(why: str) -> int:
    lines = "\n".join(escaped(ln) for ln in why.split("\n"))
    print(f"refused: {lines}", file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    waiting = "--waiting" in argv
    series = "--series" in argv
    argv = [a for a in argv if a not in ("--json", "--waiting", "--series")]
    verb, rest = (argv[0], argv[1:]) if argv else ("", [])
    takes = {"link": {"--box", "--to", "--event", "--group", "--by", "--kind", "--at",
                      "--years", "--now"},
             "seed": {"--box", "--to", "--groups", "--kind", "--now"},
             "list": {"--box", "--group"},
             "series": {"--box", "--kind"}}.get(verb)  # fmt: skip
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
    need = {"--box"} | {
        "link": {"--to", "--event", "--group", "--by"},
        "seed": {"--to", "--groups"},
    }.get(verb, set())
    flags_fit = (
        (not as_json or verb in ("list", "series"))
        and (not waiting or verb == "series")
        and (not series or verb == "link")
    )
    if takes is None or not need <= set(o) or not flags_fit:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if series:
        o["--series"] = ""
    box = Path(o["--box"])
    if not (box / "kernel.json").exists():
        return refuse("not a kernel box; init first")
    if verb == "link":
        return link(box, o, ats)
    if verb == "seed":
        return seed(box, o)
    if verb == "series":
        say(serieses(box, o.get("--kind", ""), waiting), as_json)
        return kernel.ALIVE
    say(listed(box, o.get("--group")), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
