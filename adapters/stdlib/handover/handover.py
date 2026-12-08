"""handover.py: where one project stands, to hand on. Python 3.9+.

    python adapters/stdlib/handover/handover.py --project FOLDER [--json]

    handover: populated, dashboards: 19 suggestions wait on you, 1 step flagged, 4 stacks run, 2 stacks never run
    ## waits on you
      box-full         10 suggestions waiting, of 24 rows
    ## flagged
      work.md step 03  sort: populated, 435 files: 271 sorted into 8 categories (mine/run-work-2/03-sort.md)
    ## last runs
      mend.md          mine/run-mend-4: 4 steps, nothing flagged
      mend.md step 04  batch-glance: populated, 18 questions: 9 held whole, 9 in part, 0 found nothing
    ## never run
      full.md          19 steps
    ## changed since its last run
      start.md         a file it was given is not as it was

What you would write by hand at the end of a day's work, made from what was
kept: the suggestions waiting in each record, and for each stack its last
run, step by step, each step by the one line it said. A hand-on that can be
checked: every line names the file it came from, and nothing here is
anyone's account of the work, only what the runs kept.

Flagged steps come first, since they are what the next person meets. A
stack whose files have changed since its last run is said, so an old
answer isn't handed on as a current one. When nothing waits and nothing is
flagged, it says so: an empty hand-on gives its reason.

It reads the project's records (never your key), its stacks and its run
folders, by the projects add-on. Nothing is written.

It prints a report (ci/README.md, "The report contract"); --json gives the
same as one object. Exit codes, the kernel's: 0 nothing waits and nothing
is flagged; 42 something does, a record's chain is broken, or the folder is
no project; 2 refused.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = "usage: handover.py --project FOLDER [--json]"
NAME = "handover"
STDLIB = Path(__file__).resolve().parents[1]
#: a stack with more clean steps than this is said by what ran, not a row a step
MANY = 8
#: how much of a step's line is shown
SHOWN = 110


def sibling(folder: str, module: str):
    """Another add-on's module, from its source beside this one."""
    path = STDLIB / folder / f"{module}.py"
    mod = types.ModuleType(f"handover_{module}")
    mod.__file__ = str(path)
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), mod.__dict__)
    return mod


def words_of(run: Path, stem: str) -> Path:
    """Where a run kept the words a step printed: its words folder, or the
    run's own folder in a run kept before it had one."""
    new = run.joinpath("words", stem + ".txt")
    return new if new.is_file() else run.joinpath(stem + ".txt")


def page_of(run: Path, stem: str) -> str:
    """The file of a step's that a person opens: its page, or its words in
    a run kept before steps had pages."""
    return stem + (".md" if run.joinpath(stem + ".md").is_file() else ".txt")


def said(run: Path, n: int, name: str, width: int) -> str:
    """The one line a step said: its kept report's, or its output's first."""
    stem = f"{n:0{width}d}-{name}"
    try:
        doc = json.loads((run / "reports" / f"{stem}.json").read_text(encoding="utf-8"))
        line = f"{doc['state']}, {doc['said']}"
    except (OSError, ValueError, KeyError):
        try:
            text = words_of(run, stem).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return "its output is gone"
        line = next(
            (ln.strip() for ln in text.splitlines() if ln.strip()), "said nothing"
        )
        if line.startswith("{"):  # a program's line, not a person's
            line = f"{len(text.splitlines())} lines for a program"
        line = line.removeprefix(f"{name}: ")
    return line if len(line) <= SHOWN else line[:SHOWN].rsplit(" ", 1)[0] + "…"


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
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if len(argv) != 2 or argv[0] != "--project" or not argv[1]:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    folder = Path(argv[1]).expanduser().resolve()
    if not folder.is_dir():
        print(f"refused: {folder} isn't a folder", file=sys.stderr)
        return kernel.REFUSED
    pr, st = sibling("projects", "projects"), sibling("stack", "stack")
    found = [p for p in pr.find(folder.parent, st) if p["folder"].resolve() == folder]
    if not found:
        # it couldn't look: no record, so nothing to say where the work stands
        doc = {"addon": NAME, "state": "unreachable", "groups": [],
               "said": f"{folder} holds no record, so it is no project"}  # fmt: skip
        print(
            json.dumps(doc, ensure_ascii=False)
            if as_json
            else f"{NAME}: unreachable, {doc['said']}"
        )
        return kernel.ESCALATE
    p = found[0]
    waits, flagged, last, never, changed = [], [], [], [], []
    waiting = broken = ran = 0
    for b in p["boxes"]:
        t = pr.tally(b)
        if "broken" in t:
            waits.append((b.name, f"its chain is broken: {t['broken']}"))
            broken += 1
        elif t["waiting"]:
            waiting += t["waiting"]
            waits.append((b.name, f"{pr.count(t['waiting'], 'suggestion')} waiting, of {pr.count(t['rows'], 'row')}"))  # fmt: skip
    mine: dict[str, list] = {s["file"].name: [] for s in p["stacks"]}
    for r in p["runs"]:
        s, same = pr.owner(r, p["stacks"])
        if s is not None:
            mine[s["file"].name].append((r, same))
    for s in p["stacks"]:
        name, runs = s["file"].name, mine[s["file"].name]
        if not runs:
            never.append((name, pr.count(len(s["marks"]), "step")))
            continue
        r, same = runs[0]
        rel = r["folder"].relative_to(p["folder"])
        if not same:
            changed.append((name, f"its steps are not what {rel} ran"))
        elif pr.stale(r, s, p["boxes"], st):
            changed.append((name, "a file it was given is not as it was"))
        logs = sorted(r["folder"].glob("0*-stack.txt"))
        width = len(logs[0].name.split("-")[0])
        done = st.ended(logs[0].read_text(encoding="utf-8", errors="replace"))
        last.append(
            (name, f"{rel}: {pr.count(len(r['marks']), 'step')}, {pr.said_of(r)}")
        )
        ran += 1
        clean = [n for n in sorted(done) if not done[n]["flagged"]]
        for n in sorted(done):
            step = done[n]
            line = f"{step['name']}: {said(r['folder'], n, step['name'], width)}"
            where = f"{name} step {n:0{width}d}"
            if step["flagged"]:
                opens = page_of(r["folder"], f"{n:0{width}d}-{step['name']}")
                flagged.append((where, f"{line} ({rel}/{opens})"))
            elif len(clean) <= MANY:
                last.append((where, line))
        if len(clean) > MANY:  # a long stack by what ran, not a row a step
            names: dict[str, int] = {}
            for n in clean:
                names[done[n]["name"]] = names.get(done[n]["name"], 0) + 1
            each = ", ".join(f"{k} ×{v}" if v > 1 else k for k, v in names.items())
            last.append((f"{name} steps", f"{each}: each in {rel}"))
    parts = []
    if waiting:
        parts.append(
            f"{pr.count(waiting, 'suggestion')} wait{'s' * (waiting == 1)} on you"
        )
    if broken:
        parts.append(f"{pr.count(broken, 'record')} broken")
    if flagged:
        parts.append(f"{pr.count(len(flagged), 'step')} flagged")
    if ran:
        parts.append(f"{pr.count(ran, 'stack')} run")
    if never:
        parts.append(f"{pr.count(len(never), 'stack')} never run")
    if not waiting and not broken and not flagged:
        parts.insert(0, "nothing waits on you and no step is flagged")
    groups = [("waits on you", waits), ("flagged", flagged), ("last runs", last),
              ("never run", never), ("changed since its last run", changed)]  # fmt: skip
    shown = [
        {"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
        for g, rows in groups
        if rows
    ]
    doc = {
        "addon": NAME,
        "state": "populated" if shown else "empty",  # a record, and nothing else yet
        "said": f"{p['name']}: {', '.join(parts)}",
        "groups": shown,
    }
    if as_json:
        print(json.dumps(doc, ensure_ascii=False))
    else:
        rows = [r for g in doc["groups"] for r in g["rows"]]
        w = min(max((len(escaped(r["where"])) for r in rows), default=0), 60)
        print(f"{NAME}: {doc['state']}, {escaped(doc['said'])}")
        for g in doc["groups"]:
            print(f"## {escaped(g['name'])}")
            for r in g["rows"]:
                print(f"  {escaped(r['where']):<{w}}  {escaped(r['what'])}".rstrip())
    return kernel.ESCALATE if waiting or broken or flagged else kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
