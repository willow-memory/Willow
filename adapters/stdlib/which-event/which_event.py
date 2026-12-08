"""which_event.py: which event on record each photo or clip is from. Python 3.9+.

    python adapters/stdlib/which-event/which_event.py --box DIR [--days N] [--json]

A moment is a photo or a clip as the photos and videos readers write it: a
first line with its date, time and path, the path a photo's or clip's
(.jpg, .png, .tif, .webp, .heic, .mp4, .mov, .m4v, .3gp), and, when it has GPS, a line
`at 48.858400 N, 2.294500 E`. An event is a record with a `title:` line and
a date on a line whose name says it is one (`date_rally: 2011-03`,
`date_start: 2026-07-10`, `date_end: 2026-07-13`, `date: 2019-03-15`), as
the json-paths reader writes a rally, a reunion or a show; with `lat:` and
`lng:` (or `lon:`, `latitude:`, `longitude:`) when the record has them, and
`city:`, `state_province:` or `country:` to show where.

Each moment is put with the events it may be from:

    which-event: populated, 3 photos or clips, 2 with an event, 0 too many to tell, 1 with none
    ## Ides of March 2019 (2019-03-15 to 2019-03-17, Richmond)
      rallies/clip.mov.txt:1  2019-03-16 10:02:11, the day of it, 3 km away
      rallies/dsc01.jpg.txt:1 2019-03-14 18:40:00, the day before, place not checked
    ## no event on record that day
      misc/beach.jpg.txt:1    2019-08-02 12:00:00

A moment is from an event when it was taken on one of its days, or up to
`--days` days either side (1 unless said: the ride there and back); or in
its month, when the record gives a month and no day ("that month, no day on
record"). When both have a place, the distance is said, and an event more
than 150 km away is not the one, whatever its date. A photo kept in a folder
named for the event (`IOW 2008/`, `Rides of March/`), or a file named so,
is surest of all: a word of the event's title that few titles share, or its
initials (`iow` for Isle of Wight), in the moment's path ("its folder names
it"). Then a day is surer than a month, and near (50 km or less) surer than
unchecked. A moment goes with its surest events; when two to five are as
sure, it is listed with each, "one of 2", never one chosen for it, and when
more are, it is put under "too many events to tell", with how many. A record whose date is a year alone, or
holds a ? (`2001-??`), is too loose to put a photo with, and is passed over.

It only reads: the box's files, never the photos themselves. Exit codes,
the kernel's: 0 a report (`populated`, or `empty` when the box holds no
photo or clip); 2 refused.
"""

from __future__ import annotations

import calendar
import json
import math
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "which-event"
USAGE = "usage: which_event.py --box DIR [--days N] [--json]"
#: a moment's first line, as the photos and videos readers write it
#: the kinds they read; a log's "2026-11-18 06:10 query: ..." is no photo
KINDS = r"jpe?g|png|tiff?|webp|heic|mp4|mov|m4v|3gp|3g2"
MOMENT = re.compile(
    rf"^(\d{{4}}-\d{{2}}-\d{{2}}) (\d{{2}}:\d{{2}}(?::\d{{2}})?) (\S.*\.(?i:{KINDS}))$"
)
AT = re.compile(r"^at (\d+(?:\.\d+)?) ([NS]), (\d+(?:\.\d+)?) ([EW])$")
#: a line of a record: its name, a colon, its value
FIELD = re.compile(r"^([A-Za-z_][\w.\[\]-]*):\s*(.*)$")
#: a name that says the value is when it was: date, date_rally, start_date,
#: date_start, end, when
DATE_NAME = re.compile(r"(?i)(?:^|[._])(?:date|start|end|when)(?:$|[._])")
DAY = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
MONTH = re.compile(r"^(\d{4})-(\d{2})$")
NEAR, FAR = 50.0, 150.0
#: more events than this as sure, and a moment is said to be too many to tell
MOST = 5
#: words too common in events' titles to tell one from another by
COMMON = frozenset(
    "the and for with from rally rallies run runs ride rides scooter scooters "
    "club weekender weekend annual day days tour city".split()
)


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
def files_of(cfg: dict) -> dict[str, list[tuple[int, str]]]:
    """Every file the box reads, as its lines with their numbers, put back
    together from its passages; a source's paths under its name."""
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
    out: dict[str, list[tuple[int, str]]] = {}
    for c in got:
        rows = out.setdefault(c["path"], [])
        rows += [(c["line"] + i, ln) for i, ln in enumerate(c["text"].splitlines())]
    return {p: sorted(rows) for p, rows in out.items()}


def place(text: str) -> tuple[float, float] | None:
    m = AT.match(text.strip())
    if not m:
        return None
    lat = float(m.group(1)) * (-1 if m.group(2) == "S" else 1)
    lon = float(m.group(3)) * (-1 if m.group(4) == "W" else 1)
    return lat, lon


def moments(files: dict) -> list[dict]:
    """Each photo or clip: where its passage is, when, and where it was taken."""
    out = []
    for path, rows in files.items():
        for k, (n, line) in enumerate(rows):
            m = MOMENT.match(line.strip())
            if not m:
                continue
            try:
                when = datetime.fromisoformat(f"{m.group(1)} {m.group(2)}")
            except ValueError:
                continue
            at = next((p for _, ln in rows[k + 1 : k + 4] if (p := place(ln))), None)
            named = set(kernel.words(m.group(3))) | set(kernel.words(path))
            out.append({"where": f"{path}:{n}", "when": when, "at": at, "named": named})
    return out


def coordinate(value: str) -> float | None:
    try:
        got = float(value.strip().strip("\"'"))
    except ValueError:
        return None
    return got if math.isfinite(got) else None


def span(dates: list[str]) -> tuple[date, date, bool] | None:
    """The days a record's dates cover, and whether it gives a day at all; a
    month alone covers the month. A year alone, or a ?, is None."""
    days, months = [], []
    for v in dates:
        v = v.strip().strip("\"'")
        if m := DAY.match(v):
            try:
                days.append(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
            except ValueError:
                continue
        elif (m := MONTH.match(v)) and 1 <= int(m.group(2)) <= 12:
            months.append((int(m.group(1)), int(m.group(2))))
    if days:
        return min(days), max(days), True
    if months:
        (y1, m1), (y2, m2) = min(months), max(months)
        return date(y1, m1, 1), date(y2, m2, calendar.monthrange(y2, m2)[1]), False
    return None


def events(files: dict) -> list[dict]:
    """Each record with a title and a date it can be put to a day by."""
    out = []
    for path, rows in files.items():
        fields: dict[str, list[tuple[int, str]]] = {}
        for n, line in rows:
            if m := FIELD.match(line.strip()):
                fields.setdefault(m.group(1).split(".")[-1].lower(), []).append(
                    (n, m.group(2))
                )
        title = next((v for n, v in fields.get("title", []) if v.strip()), "")
        dated = [v for k, vs in fields.items() if DATE_NAME.search(k) for _, v in vs]
        when = span(dated)
        if not title.strip() or when is None:
            continue
        lat = next((c for k in ("lat", "latitude") for _, v in fields.get(k, [])
                    if (c := coordinate(v)) is not None), None)  # fmt: skip
        lon = next((c for k in ("lng", "lon", "long", "longitude")
                    for _, v in fields.get(k, [])
                    if (c := coordinate(v)) is not None), None)  # fmt: skip
        town = ", ".join(
            v.strip()
            for k in ("city", "state_province", "country")
            for _, v in fields.get(k, [])[:1]
            if v.strip() and v.strip().lower() not in ("null", "none", "")
        )
        first = min(n for vs in fields.values() for n, _ in vs)
        ws = [w for w in kernel.words(title) if w.isalpha()]
        names = {w for w in ws if len(w) > 2 and w not in COMMON}
        if len(ws) > 2:
            names.add("".join(w[0] for w in ws))  # Isle of Wight: iow
        out.append({"title": title.strip(), "where": f"{path}:{first}",
                    "from": when[0], "to": when[1], "day": when[2],
                    "at": (lat, lon) if lat is not None and lon is not None else None,
                    "town": town, "names": names})  # fmt: skip
    return out


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """The distance between two places on the Earth, in km (haversine)."""
    (la1, lo1), (la2, lo2) = (tuple(map(math.radians, p)) for p in (a, b))
    h = (
        math.sin((la2 - la1) / 2) ** 2
        + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(min(1.0, h)))


def fit(moment: dict, event: dict, days: int) -> tuple[int, str] | None:
    """How sure it is that the moment is from the event, and what that is
    said as; None when it isn't."""
    d = moment["when"].date()
    if event["day"]:
        if event["from"] <= d <= event["to"]:
            when, sure = "the day of it", 2
        elif event["from"] - timedelta(days=days) <= d < event["from"]:
            n = (event["from"] - d).days
            when, sure = "the day before" if n == 1 else f"{n} days before", 2
        elif event["to"] < d <= event["to"] + timedelta(days=days):
            n = (d - event["to"]).days
            when, sure = "the day after" if n == 1 else f"{n} days after", 2
        else:
            return None
    elif event["from"] <= d <= event["to"]:
        when, sure = "that month, no day on record", 0
    else:
        return None
    said = [when]
    if moment["named"] & event["names"]:
        sure += 3
        said.append("its folder names it")
    if moment["at"] and event["at"]:
        far = km(moment["at"], event["at"])
        if far > FAR:
            return None
        sure += 1 if far <= NEAR else 0
        said.append(f"{far:.0f} km away")
    else:
        said.append("place not checked")
    return sure, ", ".join(said)


def heading(event: dict) -> str:
    when = (
        f"{event['from']}" if event["from"] == event["to"]
        else f"{event['from']} to {event['to']}" if event["day"]
        else f"{event['from']:%Y-%m}"
    )  # fmt: skip
    return f"{event['title']} ({when}{', ' + event['town'] if event['town'] else ''})"


def matched(found: list[dict], records: list[dict], days: int):
    """Each event's moments, and the moments that fit none: a moment goes
    with its surest events, every one as sure."""
    by_event: dict[int, list[tuple[str, str]]] = {}
    alone, crowded = [], []
    for mo in sorted(found, key=lambda m: (m["when"], m["where"])):
        fits = [(f, i) for i, ev in enumerate(records) if (f := fit(mo, ev, days))]
        stamp = f"{mo['when']:%Y-%m-%d %H:%M:%S}"
        if not fits:
            alone.append((mo["where"], stamp))
            continue
        best = max(f[0] for f, _ in fits)
        top = [(f, i) for f, i in fits if f[0] == best]
        if len(top) > MOST:
            crowded.append((mo["where"], f"{stamp}, one of {len(top)} events "
                            "as likely; a folder named for it would tell"))  # fmt: skip
            continue
        for f, i in top:
            share = f", one of {len(top)}" if len(top) > 1 else ""
            by_event.setdefault(i, []).append((mo["where"], f"{stamp}, {f[1]}{share}"))
    return by_event, crowded, alone


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--days"):
            opts[a] = next(it, "")
        else:
            args.append(a)
    days = opts.get("--days", "1")
    if not opts.get("--box") or args or not days.isdigit():
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    files = files_of(kernel.config(box))
    found, records = moments(files), events(files)
    if not found:
        n = len(records)
        said = (
            f"no photo or clip in the box; {n} event{'s' if n != 1 else ''} on record"
        )
        say(report(NAME, "empty", said, []), as_json)
        return kernel.ALIVE
    by_event, crowded, alone = matched(found, records, int(days))
    groups = [
        (heading(records[i]), rows)
        for i, rows in sorted(
            by_event.items(), key=lambda kv: (records[kv[0]]["from"], kv[0])
        )
    ]
    groups.append(("too many events to tell", crowded))
    groups.append(("no event on record that day", alone))
    n, none, many = len(found), len(alone), len(crowded)
    said = (f"{n} photo{'s' if n != 1 else ''} or clip{'s' if n != 1 else ''}, "
            f"{n - none - many} with an event, {many} too many to tell, "
            f"{none} with none")  # fmt: skip
    say(report(NAME, "populated", said, groups), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
