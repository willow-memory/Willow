"""consent_register.py: a narrator's grants (keep, publish, publish with
their name), who holds them, and until when, sealed; an export refuses a
line without one. Python 3.9+.

    python adapters/stdlib/consent-register/consent_register.py grant  --box DIR --narrator NAME --files PATH --may LEVEL --held-by WHO [--until DATE] [--now TS]
    python adapters/stdlib/consent-register/consent_register.py list   --box DIR [--now TS] [--json]
    python adapters/stdlib/consent-register/consent_register.py export --box DIR --files PATH --as publish|named [--now TS]

A grant is what a narrator said yes to, about their files in the box (PATH,
a file or a folder as the box names its passages): `keep` (the archive
keeps them), `publish` (shown, without their name), `named` (shown with
it), or `none` (they took it back). `grant` hands it to the kernel as a
proposal, with the day it was given; it stands only once the box's keeper
seals it with their key. The newest sealed grant over a file is the one
that stands, so a narrator withdraws by a `none` grant, sealed like any
other, and the earlier one stays on the record, replaced. A grant with an
`--until` day ends after it.

`list` prints a report of every grant: standing, waiting on a seal,
replaced, or ended. `export` prints each passage under PATH that a standing
grant lets out, `named` with the narrator's name under it, and refuses each
one without: it names the file and why, and writes nothing.

Exit codes, the kernel's: `grant` 42, a grant waits on the seal; `list` 0,
or 42 when one waits; `export` 0 when every passage went out, 42 when one
was refused for want of a grant; 2 refused. It writes only through the
kernel (a bite and a proposal); it never seals, and never reads the key.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "consent-register"
USAGE = (
    "usage: consent_register.py grant --box DIR --narrator NAME --files PATH --may keep|publish|named|none"
    " --held-by WHO [--until DATE] [--now TS]\n"
    "       consent_register.py list --box DIR [--now TS] [--json]\n"
    "       consent_register.py export --box DIR --files PATH --as publish|named [--now TS]"
)
#: what each grant lets the holder do, least first
LEVELS = ("none", "keep", "publish", "named")
SAYS = {
    "none": "taken back",
    "keep": "kept, not shown",
    "publish": "shown without their name",
    "named": "shown with their name",
}
FIELDS = ("Narrator", "Files", "May", "Held by", "Given", "Until")
ROOT = "consent/"


# ── the report: the shape every report add-on prints (ci/README.md) ─────────
def report(addon: str, state: str, said: str, groups: list) -> dict:
    """A report: its state, one line said, and each group's rows (where,
    what); a group named None comes first and has no heading."""
    return {"addon": addon, "state": state, "said": said,
            "groups": [{"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
                       for g, rows in groups if rows]}  # fmt: skip


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(r["where"]) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {doc['said']}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {g['name']}")
        out += [f"  {r['where']:<{w}}  {r['what']}".rstrip() for r in g["rows"]]
    return "\n".join(out)


def say(doc: dict, as_json: bool) -> None:
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))


# ── a grant, as text and back ───────────────────────────────────────────────
def text_of(g: dict) -> str:
    return "".join(f"{f}: {g[f]}\n" for f in FIELDS)


def parse(text: str) -> dict | None:
    """A grant's fields from its text, or None when it isn't one this wrote."""
    got = {}
    for line in text.splitlines():
        k, sep, v = line.partition(": ")
        if sep and k in FIELDS and k not in got:
            got[k] = v
    if set(got) != set(FIELDS) or got["May"] not in LEVELS:
        return None
    return got


def covers(files: str, path: str) -> bool:
    """A grant's PATH covers a passage's file: the file itself, or a file in
    the folder it names, never a name that only starts the same."""
    files = files.rstrip("/")
    return path == files or path.startswith(files + "/")


def grants(box: Path, rows: list[dict]) -> list[dict]:
    """Every grant proposed that passed the door: its fields, its subject,
    its proposal's row, and the seal row that holds it (None while it waits),
    read while its file still hashes to its subject."""
    good = kernel.sealed(box, rows)
    out = []
    for r in rows:
        if r["kind"] != "proposal" or r.get("verdict") != "pass":
            continue
        subj = r["subject"]
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(prop, dict) or not str(prop.get("path", "")).startswith(ROOT):
            continue
        if kernel.subject_of(prop) != subj or (g := parse(prop["data"])) is None:
            continue
        seal = good.get(subj)
        if seal is not None and kernel.standing(box, rows, subj, seal)[2] is not None:
            seal = None
        out.append({**g, "subject": subj, "path": prop["path"], "seal": seal})
    return out


def ended(g: dict, today: date) -> bool:
    return g["Until"] != "no end" and date.fromisoformat(g["Until"]) < today


def standing_for(gs: list[dict], path: str, today: date) -> dict | None:
    """The grant that stands over a file: the last sealed that covers it,
    unless that one has ended (an ended grant lets nothing out, and an
    earlier one doesn't stand in for it)."""
    sealed = [g for g in gs if g["seal"] is not None and covers(g["Files"], path)]
    if not sealed:
        return None
    last = max(sealed, key=lambda g: g["seal"]["n"])
    return None if ended(last, today) else last


# ── the verbs ───────────────────────────────────────────────────────────────
def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def slug(text: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())) or "narrator"


def grant(box: Path, g: dict, ts: str) -> int:
    asked = f"consent {g['Narrator']} {g['Files']}"
    got, said = quiet(kernel.bite, box, asked, ts)
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    served = json.loads(said).get("served", [])
    cites = sorted(
        {c["id"] for c in served if covers(g["Files"], c["where"].rsplit(":", 1)[0])}
    )
    until = "" if g["Until"] == "no end" else f", until {g['Until']}"
    prop = {
        "path": f"{ROOT}{slug(g['Narrator'])}/{g['Given']}-{g['May']}.md",
        "data": text_of(g),
        "cites": cites,
        "claim": f"{g['Narrator']}'s grant: {g['Files']} {SAYS[g['May']]}, held by {g['Held by']}{until}",
    }
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def show(box: Path, gs: list[dict], today: date, as_json: bool) -> int:
    last: dict[str, int] = {}  # a grant's files → the newest seal over exactly them
    for g in gs:
        if g["seal"] is not None:
            last[g["Files"]] = max(last.get(g["Files"], -1), g["seal"]["n"])
    groups: dict[str, list] = {
        "standing": [],
        "waiting on your seal": [],
        "ended": [],
        "replaced": [],
    }
    for g in gs:
        until = "no end" if g["Until"] == "no end" else f"until {g['Until']}"
        what = f"{g['Narrator']}: {g['Files']} {SAYS[g['May']]}, held by {g['Held by']}, given {g['Given']}, {until}"
        if g["seal"] is None:
            groups["waiting on your seal"].append((g["subject"][:21] + "…", what))
        elif g["seal"]["n"] < last[g["Files"]]:
            groups["replaced"].append((g["path"], what))
        elif ended(g, today):
            groups["ended"].append((g["path"], what))
        else:
            groups["standing"].append((g["path"], what))
    n = {k: len(v) for k, v in groups.items()}
    if not gs:
        say(report(NAME, "empty", "no grant proposed yet", []), as_json)
        return kernel.ALIVE
    said = f"{n['standing']} standing, {n['waiting on your seal']} waiting on your seal, {n['ended']} ended, {n['replaced']} replaced"
    say(report(NAME, "populated", said, list(groups.items())), as_json)
    return kernel.ESCALATE if n["waiting on your seal"] else kernel.ALIVE


def export(box: Path, gs: list[dict], files: str, need: str, today: date) -> int:
    pile = [
        c for c in kernel.pile_of_box(kernel.config(box)) if covers(files, c["path"])
    ]
    if not pile:
        return refuse(f"the box has no passage under {files}")
    refused: dict[str, str] = {}
    out = 0
    for c in pile:
        g = standing_for(gs, c["path"], today)
        if g is None or LEVELS.index(g["May"]) < LEVELS.index(need):
            if g is None:
                why = "no standing grant"
            else:
                why = f"{g['Narrator']}'s grant says {SAYS[g['May']]}"
            refused.setdefault(c["path"], why)
            continue
        print(f"## {c['path']}:{c['line']}\n\n{c['text']}\n")
        if need == "named":
            print(f"— {g['Narrator']}\n")
        out += 1
    for path, why in refused.items():
        print(f"refused  {path}: {why}", file=sys.stderr)
    print(
        f"exported {out} of {len(pile)} passages; refused {len(pile) - out}",
        file=sys.stderr,
    )
    return kernel.ESCALATE if refused else kernel.ALIVE


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("grant", "list", "export"):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    verb, rest = argv[0], argv[1:]
    takes = {"--box", "--now"} | {
        "grant": {"--narrator", "--files", "--may", "--held-by", "--until"},
        "list": set(),
        "export": {"--files", "--as"},
    }[verb]
    needs = {
        "grant": {"--narrator", "--files", "--may", "--held-by"},
        "list": set(),
        "export": {"--files", "--as"},
    }[verb]
    opts: dict[str, str] = {}
    as_json = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--json" and verb == "list":
            as_json = True
            i += 1
        elif a in takes and i + 1 < len(rest) and a not in opts:
            opts[a] = rest[i + 1]
            i += 2
        else:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
    if "--box" not in opts or not needs <= set(opts):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").is_file():
        return refuse(f"not a box: {box}")
    ts = opts.get("--now") or kernel.now()
    try:
        today = date.fromisoformat(ts[:10])
    except ValueError:
        return refuse("--now is a date, YYYY-MM-DD, or a time after it")
    if any("\n" in v or "\r" in v for v in opts.values()):
        return refuse("a value is one line")
    files = opts.get("--files", "").strip()
    if "--files" in opts and (
        not files or files.startswith(("/", "\\")) or ".." in Path(files).parts
    ):
        return refuse(
            "--files is a file or folder as the box names it: plain and relative"
        )
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return refuse("the record doesn't verify: " + "; ".join(breaks))
    if verb == "list":
        return show(box, grants(box, rows), today, as_json)
    if verb == "export":
        if opts["--as"] not in ("publish", "named"):
            return refuse("--as is publish or named")
        return export(box, grants(box, rows), files, opts["--as"], today)
    if opts["--may"] not in LEVELS:
        return refuse("--may is keep, publish, named or none")
    narrator, holder = opts["--narrator"].strip(), opts["--held-by"].strip()
    if not narrator or not holder:
        return refuse("a grant names its narrator and who holds it")
    until = "no end"
    if "--until" in opts:
        try:
            day = date.fromisoformat(opts["--until"])
        except ValueError:
            return refuse("--until is a date, YYYY-MM-DD")
        if day < today:
            return refuse(f"--until {day.isoformat()} has already passed")
        until = day.isoformat()
    g = {
        "Narrator": narrator,
        "Files": files.rstrip("/"),
        "May": opts["--may"],
        "Held by": holder,
        "Given": today.isoformat(),
        "Until": until,
    }
    return grant(box, g, ts)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
