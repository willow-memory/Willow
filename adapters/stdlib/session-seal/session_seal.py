"""session_seal.py: one seal at the end of a session, over all of it. Python 3.9+.

    python adapters/stdlib/session-seal/session_seal.py --box DIR [--index INDEX] [--with FILE] [--log FILE] [--now TS] [--json]
    python adapters/stdlib/session-seal/session_seal.py --box DIR check [--log FILE] [--json]

A session is the record's rows since the last one was bundled (from row 0,
the first time). Its bundle is every row by number, kind and hash, and what
came of each: what was asked, what found nothing, what was proposed and
approved. No words, since the record keeps none.

The bundle goes in through the kernel's own verbs, so nothing here can
approve it: a bite asks "session FROM to TO", and the bundle is proposed as
the answer to it, citing nothing. It waits for the person's seal, made with
`kernel.py seal` and their key: yes, these were my actions. Not sealing it
is the No; the rows stay on the record either way. Then one `session` row
says which rows it covers and its subject.

`check` reads each session back: sealed, waiting, or broken, when its
bundle no longer matches the record row for row. It prints a report, as
every report add-on does (adapters/stdlib/ci/README.md, the report
contract), a group per state, and `--json` gives the same report as one
JSON object. Closing a session with `--json` gives its report too: what it
bundled, and the one proposal waiting on the person's seal. `check` as a function prints its own lines, as it always has.

With `--index INDEX`, an index of the box's folder that index-cache keeps
current, the bite is answered from it by indexed-bite, the same row on
the record without reading every file again: on a big folder, seconds
instead of a minute. An index that isn't current, or indexed-bite,
index-cache or scan not here, and the kernel reads the folder as before.

With `--log FILE`, a log kept beside the box, a line a row, each line
naming the hash of the one before it, the bundle holds where the log ended:
its lines, and the hash of the last. A log's last line has no later one to
vouch for it, so a cut or an edit there doesn't show in the log itself;
sealed with the session, it is pinned under the person's key. `check --log
FILE` holds the log to the last sealed session that names one: it holds
(perhaps with lines since), it was cut short, or the line it ended at was
rewritten.

Exit codes, the kernel's: 0 nothing waits (for `check`, every session
sealed, or none yet: empty); 42 a session waits on the person's seal, or
(for `check`) one's bundle is broken; 2 refused (a record that doesn't
verify, a bad command line).
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "session-seal"
KIND = "session"
#: The kernel's own words for what came of a row, in the order looked for.
SAID = ("state", "verdict")


def came_of(r: dict) -> str:
    """A row as its kind and what came of it: `bite: empty`, `proposal: pass`."""
    if r["kind"] == "bite":
        if r.get("answered_by"):
            return "bite: sealed"
        return "bite: served" if r.get("served") else "bite: empty"
    for k in SAID:
        if isinstance(r.get(k), str) and r[k]:
            return f"{r['kind']}: {r[k]}"
    return r["kind"]


def start(rows: list[dict]) -> int:
    """The open session's first row: just past the last `session` row."""
    done = [r["n"] for r in rows if r["kind"] == KIND]
    return done[-1] + 1 if done else 0


def bundle(rows: list[dict], first: int) -> dict:
    """Rows `first` to the tip, each by number, kind and hash, with counts."""
    mine = rows[first:]
    told = [came_of(r) for r in mine]
    return {
        "from": first,
        "to": mine[-1]["n"],
        "tip": mine[-1]["hash"],
        "rows": [[r["n"], r["kind"], r["hash"]] for r in mine],
        "came_of": {t: told.count(t) for t in sorted(set(told))},
    }


def log_end(path: Path) -> dict | None:
    """--log FILE: where a log beside the box ends, its lines and the hash of
    the last; None when it can't be read as text."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    tip = hashlib.sha256(lines[-1].encode()).hexdigest() if lines else ""
    return {"rows": len(lines), "tip": tip}


def log_held(box: Path, rows: list[dict], path: Path) -> tuple[str, str]:
    """The log against the last sealed session that names where it ended:
    (where, what), what one of `holds`, `cut short`, `rewritten`, `not
    sealed yet` or `unreadable`."""
    good = kernel.sealed(box, rows)
    pinned = None
    for s in (r for r in rows if r["kind"] == KIND):
        subj = str(s.get("subject", ""))
        if subj not in good:
            continue
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
            end = (
                json.loads(prop["data"]).get("log")
                if kernel.subject_of(prop) == subj
                else None
            )
            pinned = (int(end["rows"]), str(end["tip"]), s) if end else pinned
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return str(path), "unreadable"
    if pinned is None:
        return str(path), "not sealed yet"
    want, tip, s = pinned
    where = f"rows {s.get('from')} to {s.get('to')}: {want} lines"
    if len(lines) < want:
        return where, f"cut short: {len(lines)} lines now"
    if want and hashlib.sha256(lines[want - 1].encode()).hexdigest() != tip:
        return where, f"rewritten at line {want - 1}"
    return where, f"holds: {len(lines) - want} lines since"


def quiet(fn, *args) -> tuple[int, str]:
    """A kernel verb run with its printing caught: (exit code, what it said)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def indexed_bite():
    """indexed-bite's module, for the bite from an index; None when it isn't here."""
    path = Path(__file__).resolve().parents[1] / "indexed-bite" / "indexed_bite.py"
    if not path.is_file():
        return None
    mod = types.ModuleType("session_seal_indexed_bite")
    mod.__file__ = str(path)
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), mod.__dict__)
    return mod


def bitten(box: Path, ask: str, ts: str, index: Path | None) -> tuple[int, str]:
    """The session's bite: from the index while it is current, else the
    kernel's own, reading the folder. (exit code, what it said)"""
    ib = indexed_bite() if index is not None else None
    if ib is not None:
        try:
            doc = ib.indexed(box, ask, index, ts)
        except (OSError, ValueError):
            doc = None  # an index half there: the kernel reads the folder
        if doc is not None:
            return kernel.ALIVE, ""
    return quiet(kernel.bite, box, ask, ts)


#: what --with may carry: the person's corrections in the session, in their words
WITH_MOST, SAID_MOST = 50, 2_000


def corrections(path: Path) -> list[str] | None:
    """--with FILE: a JSON list of what the person said to correct the
    assistant this session, each in their own words; None when it isn't one,
    or holds more than a seal is read for."""
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(got, list) or len(got) > WITH_MOST:
        return None
    if not all(isinstance(t, str) and t.strip() and len(t) <= SAID_MOST for t in got):
        return None
    return [t.strip() for t in got]


def close(
    box: Path, ts: str, as_json: bool = False, index: Path | None = None,
    corrected: list[str] | None = None, log: dict | None = None,
) -> int:  # fmt: skip
    rows, _ = kernel.read(box / "record.jsonl")
    first = start(rows)
    if first >= len(rows):
        if as_json:
            say(report(NAME, "empty", "nothing since the last session; nothing to seal", []), True)  # fmt: skip
        else:
            print("Nothing since the last session; nothing to seal.")
        return kernel.ALIVE
    b = bundle(rows, first)
    if corrected:  # the person's corrections, sealed with the session, once
        b["corrections"] = corrected
    if log is not None:  # where the log beside the box ended, pinned by the seal
        b["log"] = log
    ask = f"session {b['from']} to {b['to']}"
    code, said = bitten(box, ask, ts, index)
    if code == kernel.REFUSED:
        print(f"refused: the kernel wouldn't take the bite: {said.strip()}",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    prop = {
        "path": f"sessions/{b['from']}-{b['to']}.json",
        "data": kernel.canon(b),
        "cites": [],
        "claim": f"yes, these were my actions: rows {b['from']} to {b['to']}"
        + (
            f", and {len(corrected)} correction{'s' * (len(corrected) != 1)} of yours"
            if corrected
            else ""
        )
        + (f", and your log's {log['rows']} lines" if log is not None else ""),
    }
    code, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    subj = kernel.subject_of(prop)
    if code != kernel.ESCALATE:
        print(f"refused: the kernel's door: {said.strip()}", file=sys.stderr)
        return kernel.REFUSED
    row = kernel.append(box, ts, KIND, who="session-seal", subject=subj,
                        **{"from": b["from"], "to": b["to"]})  # fmt: skip
    if as_json:  # the same, as the report a stack asks for
        said = f"session rows {b['from']} to {b['to']}: {len(b['rows'])} rows, " + ", ".join(
            f"{n} {t}" for t, n in b["came_of"].items())  # fmt: skip
        say(report(NAME, "populated", said, [("waiting on your seal", [(f"row {row['n']}", subj)])]), True)  # fmt: skip
        return kernel.ESCALATE
    print(f"session rows {b['from']} to {b['to']}: {len(b['rows'])} rows, "
          + ", ".join(f"{n} {t}" for t, n in b["came_of"].items()))  # fmt: skip
    print(f"waiting on your seal (row {row['n']}): {subj}")
    print(f"  seal it:  python kernel.py seal --box {box} {subj}")
    print("  or leave it unsealed: the rows stay on the record either way")
    return kernel.ESCALATE


def each_session(box: Path, rows: list[dict]) -> list[tuple[str, str, str]]:
    """Each `session` row read back: (its span, `sealed`, `waiting` or
    `broken`, its subject). Broken is a bundle no longer the record's rows."""
    good = kernel.sealed(box, rows)
    out = []
    for s in (r for r in rows if r["kind"] == KIND):
        subj = str(s.get("subject", ""))
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
            ok = kernel.subject_of(prop) == subj
            b = json.loads(prop["data"])
            ok = ok and b["rows"] == [[r["n"], r["kind"], r["hash"]]
                                      for r in rows[b["from"]:b["to"] + 1]]  # fmt: skip
        except (OSError, ValueError, KeyError, TypeError):
            ok = False
        state = "broken" if not ok else "sealed" if subj in good else "waiting"
        out.append((f"rows {s.get('from')} to {s.get('to')}", state, subj))
    return out


def tally(told: list[tuple[str, str, str]], rows: list[dict]) -> str:
    """The sessions counted, and the rows since the last, on one line."""
    n = {k: sum(1 for _, s, _ in told if s == k) for k in ("waiting", "broken")}
    return (f"{len(told)} sessions: {len(told) - n['waiting'] - n['broken']} "
            f"sealed, {n['waiting']} waiting, {n['broken']} broken; "
            f"{len(rows) - start(rows)} rows since, not yet bundled")  # fmt: skip


def check(box: Path, rows: list[dict]) -> int:
    told = each_session(box, rows)
    for span, state, subj in told:
        if state == "broken":
            print(f"broken   {span}: its bundle no longer matches the record")
        elif state == "sealed":
            print(f"sealed   {span}")
        else:
            print(f"waiting  {span}: {subj}")
    print(tally(told, rows))
    if any(s == "broken" for _, s, _ in told):
        return kernel.REFUSED
    return kernel.ESCALATE if any(s == "waiting" for _, s, _ in told) else kernel.ALIVE


#: the report's groups, in its order: what waits on you first
GROUPS = {
    "broken": ("broken", "its bundle no longer matches the record: {subj}"),
    "waiting": ("waiting on your seal", "python kernel.py seal --box {box} {subj}"),
    "sealed": ("sealed", "{subj}"),
}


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


def check_report(
    box: Path, rows: list[dict], log: Path | None = None
) -> tuple[dict, int]:
    """`check` as a report, by state, and its exit code: 42 when a session
    waits on your seal or its bundle is broken, both yours to look at, or
    the log named is cut short or rewritten."""
    told = each_session(box, rows)
    held = log_held(box, rows, log) if log is not None else None
    bad = held is not None and held[1].startswith(("cut short", "rewritten"))
    if not told and held is not None:
        said = f"no session bundled yet; your log: {held[1]}"
        return report(NAME, "populated", said, [("your log", [held])]), kernel.ALIVE
    if not told:
        said = (f"no session bundled yet; {len(rows) - start(rows)} rows since,"
                " not yet bundled")  # fmt: skip
        return report(NAME, "empty", said, []), kernel.ALIVE
    groups = [(name, [(span, what.format(box=box, subj=subj))
                      for span, s, subj in told if s == state])
              for state, (name, what) in GROUPS.items()]  # fmt: skip
    code = kernel.ESCALATE if any(s != "sealed" for _, s, _ in told) else kernel.ALIVE
    said = tally(told, rows)
    if held is not None:
        groups.insert(0, ("your log", [held]))
        said += f"; your log: {held[1].split(':')[0]}"
    return report(NAME, "populated", said, groups), kernel.ESCALATE if bad else code


def main(argv: list[str]) -> int:
    opts: dict[str, str] = {}
    args: list[str] = []
    it = iter(argv)
    for a in it:
        if a in ("--box", "--now", "--index", "--with", "--log"):
            opts[a] = next(it, "")
        elif a == "--json":
            opts[a] = "yes"
        else:
            args.append(a)
    if (
        not opts.get("--box")
        or args not in ([], ["check"])
        or opts.get("--index") == ""
        or opts.get("--with") == ""
        or opts.get("--log") == ""
        or ("--with" in opts and args)
    ):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return kernel.REFUSED
    if args == ["check"]:
        doc, code = check_report(
            box, rows, Path(opts["--log"]) if "--log" in opts else None
        )
        say(doc, "--json" in opts)
        return code
    index = Path(opts["--index"]) if "--index" in opts else None
    corrected = None
    if "--with" in opts:
        corrected = corrections(Path(opts["--with"]))
        if corrected is None:
            print(f"refused: {opts['--with']} isn't a list of what you said, "
                  f"{WITH_MOST} at most, each {SAID_MOST} characters at most",
                  file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
    log = None
    if "--log" in opts:
        log = log_end(Path(opts["--log"]))
        if log is None:
            print(f"refused: {opts['--log']} isn't a log that can be read",
                  file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
    return close(
        box, opts.get("--now") or kernel.now(), "--json" in opts, index, corrected, log
    )


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
