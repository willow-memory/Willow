"""forecasts.py: a prediction written down before the outcome, settled by your
seal, and scored. Python 3.9+.

    python adapters/stdlib/forecasts/forecasts.py wager  --box DIR --p P [--now TS] CLAIM...
    python adapters/stdlib/forecasts/forecasts.py settle --box DIR [--now TS] ROW yes|no
    python adapters/stdlib/forecasts/forecasts.py score  --box DIR [--json]

`wager` writes a `wager` row: how likely you think the claim is (P, between
0.01 and 0.99) and the claim's SHA-256. The record keeps no words, so keep the
claim yourself; the hash says later that it was this claim and no other.

`settle` proposes what happened through the kernel's own door, like any
suggestion: it waits for your seal, made with `kernel.py seal` and your key.
Code never settles a wager; an outcome counts only once you have sealed it.

`score` reads the record back: each wager open, waiting on your seal, or
settled, and over the settled ones the Brier score (0 is prophecy, 0.25 is a
coin at 50%), the log score, and for each band of confidence how often you
were right. A wager with both outcomes sealed (`conflicting`), or a sealed outcome
whose file is no longer the bytes you sealed (`broken`), is said and not
scored. `score` prints a report, as every report add-on does
(adapters/stdlib/ci/README.md, the report contract), a group per state and
one for the bands, and `--json` gives the same report as one JSON object:

    forecasts: populated, 2 settled, 1 open of 3 wagers; Brier 0.065, log score 0.290 over 2 settled
    ## open
      row 3         p 0.6
    ## settled
      row 1         p 0.8, it happened
      row 2         p 0.3, it didn't
    ## by confidence, over the settled
      said 0.7-0.8  right 100% of 1
      said 0.8-0.9  right 100% of 1

Exit codes, the kernel's: `wager` 0; `settle` 42, waiting on your seal;
`score` 0 (no wagers, empty; or nothing waits on you), or 42 when an
outcome waits on your seal, or one is conflicting or broken; 2 refused (a
record that doesn't verify, a row that isn't a wager, one already settled,
a bad command line).
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

WHO = "forecasts"
NAME = "forecasts"
LOW, HIGH = 0.01, 0.99
_EPS = 1e-9
#: confidence bands, stated in the direction believed (a p below 0.5 is folded)
BIN_EDGES = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
SAID = {"yes": True, "no": False}


# ── the scores: willow-bot's one script's calibration.py, unchanged ─────────
def brier(confidence: float, outcome: bool) -> float:
    """Squared distance between what you said and what happened."""
    return (confidence - (1.0 if outcome else 0.0)) ** 2


def log_score(confidence: float, outcome: bool) -> float:
    """Negative log likelihood of the outcome under your stated belief."""
    p = confidence if outcome else 1.0 - confidence
    return -math.log(max(p, _EPS))


def fold(pair: tuple[float, bool]) -> tuple[float, bool]:
    """A claim thought false is a true claim restated: for the bands only."""
    p, o = pair
    return (1.0 - p, not o) if p < 0.5 else (p, o)


def bins(pairs: list[tuple[float, bool]]) -> list[dict]:
    """For each band of stated confidence, how often you were right. Empty
    bands are kept, so the whole range shows."""
    out = []
    for lo, hi in zip(BIN_EDGES, BIN_EDGES[1:]):
        members = [(c, o) for c, o in pairs if lo <= c < hi or (hi == 1.0 and c == 1.0)]
        n = len(members)
        out.append({"lo": lo, "hi": hi, "n": n,
                    "hit_rate": sum(1 for _, o in members if o) / n if n else None})  # fmt: skip
    return out


# ── the record ──────────────────────────────────────────────────────────────
def proposal(wager: dict, happened: bool) -> dict:
    """What the person seals: this wager's row hash and what happened."""
    return {
        "path": f"forecasts/{wager['n']}.json",
        "data": kernel.canon({"wager": wager["hash"], "happened": happened}),
        "cites": [],
        "claim": f"wager {wager['n']}: it " + ("happened" if happened else "didn't"),
    }


def outcomes(box: Path, rows: list[dict]) -> dict[int, dict]:
    """Each wager by row: its p, and what came of it: `open`, `waiting` (a
    settle row not yet sealed), `settled` with `happened`, `conflicting`
    (both outcomes sealed), or `broken` (a sealed outcome whose file is no
    longer the bytes sealed). A seal counts only while its proof holds under
    the person's key and its file is still the bytes sealed."""
    good = kernel.sealed(box, rows)
    out = {r["n"]: {"p": r["p"], "state": "open"} for r in rows if r["kind"] == "wager"}
    by_n = {r["n"]: r for r in rows}
    sealed: dict[int, set[bool]] = {}
    for r in rows:
        w = out.get(r.get("wager")) if r["kind"] == "settle" else None
        if w is None:
            continue
        for happened in (True, False):
            subj = kernel.subject_of(proposal(by_n[r["wager"]], happened))
            if subj != r.get("subject"):
                continue
            if subj in good:
                if kernel.standing(box, rows, subj, good[subj])[2] is None:
                    sealed.setdefault(r["wager"], set()).add(happened)
                else:
                    w["broken"] = True
            elif w["state"] == "open":
                w["state"] = "waiting"
    for n, said in sealed.items():
        if len(said) > 1:
            out[n].update(state="conflicting")
        else:
            out[n].update(state="settled", happened=said.pop())
    for w in out.values():
        if w.pop("broken", False):
            w["state"] = "broken"
    return out


def quiet(fn, *args) -> tuple[int, str]:
    """A kernel verb run with its printing caught: (exit code, what it said)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


# ── the verbs ───────────────────────────────────────────────────────────────
def wager(box: Path, p: float, claim: str, ts: str) -> int:
    row = kernel.append(box, ts, "wager", who=WHO, p=p, claim=kernel.h256(claim))
    print(f"wager row {row['n']}: p {p:g}, claim {row['claim'][:12]}…")
    print("the record keeps no words: keep the claim yourself")
    print(f"  settle it:  forecasts.py settle --box {box} {row['n']} yes|no")
    return kernel.ALIVE


def settle(box: Path, rows: list[dict], n: int, happened: bool, ts: str) -> int:
    w = next((r for r in rows if r["n"] == n and r["kind"] == "wager"), None)
    if w is None:
        return refuse(f"row {n} is not a wager")
    if outcomes(box, rows)[n]["state"] in ("settled", "conflicting", "broken"):
        return refuse(f"wager {n} is settled already; your seal is on it")
    code, said = quiet(kernel.bite, box, f"wager {n} settled", ts)
    if code == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    prop = proposal(w, happened)
    code, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if code != kernel.ESCALATE:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    kernel.append(box, ts, "settle", who=WHO, wager=n, subject=subj)
    print(f"wager {n}: {prop['claim'].split(': ', 1)[1]}, waiting on your seal")
    print(f"  seal it:  python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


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


#: the report's groups, by a wager's state, in its order: what waits on you first
GROUPS = {
    "broken": "broken: a sealed outcome's file is no longer the bytes you sealed",
    "conflicting": "conflicting: you sealed both outcomes",
    "waiting": "waiting on your seal",
    "open": "open",
    "settled": "settled",
}
WAITS = ("waiting", "conflicting", "broken")


def wagered(w: dict) -> str:
    """A wager's p, and for a settled one what happened."""
    if w["state"] != "settled":
        return f"p {w['p']:g}"
    return f"p {w['p']:g}, it " + ("happened" if w["happened"] else "didn't")


def scored(box: Path, rows: list[dict]) -> tuple[dict, int]:
    """Each wager by its state, the Brier and log scores over the settled ones
    and the bands, as a report; and its exit code: 42 when one waits on you."""
    told = outcomes(box, rows)
    if not told:
        said = "no wagers yet: wager first, settle after"
        return report(NAME, "empty", said, []), kernel.ALIVE
    pairs = [(w["p"], w["happened"]) for w in told.values() if w["state"] == "settled"]
    counts = {s: sum(1 for w in told.values() if w["state"] == s)
              for s in ("settled", "waiting", "open", "conflicting", "broken")}  # fmt: skip
    said = ", ".join(f"{c} {s}" for s, c in counts.items() if c)
    said += f" of {len(told)} wagers; "
    if pairs:
        b = sum(brier(p, o) for p, o in pairs) / len(pairs)
        ls = sum(log_score(p, o) for p, o in pairs) / len(pairs)
        said += f"Brier {b:.3f}, log score {ls:.3f} over {len(pairs)} settled"
    else:
        said += "nothing settled yet: an outcome counts once you seal it"
    groups = [(name, [(f"row {n}", wagered(w)) for n, w in told.items()
                      if w["state"] == state])
              for state, name in GROUPS.items()]  # fmt: skip
    bands = [(f"said {b['lo']:.1f}-{b['hi']:.1f}",
              f"right {b['hit_rate']:.0%} of {b['n']}")
             for b in bins([fold(x) for x in pairs]) if b["n"]]  # fmt: skip
    groups.append(("by confidence, over the settled", bands))
    code = kernel.ESCALATE if any(counts[s] for s in WAITS) else kernel.ALIVE
    return report(NAME, "populated", said, groups), code


def score(box: Path, rows: list[dict], as_json: bool = False) -> int:
    doc, code = scored(box, rows)
    say(doc, as_json)
    return code


def usage() -> int:
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("wager", "settle", "score"):
        return usage()
    verb, opts, words = argv[0], {}, []
    it = iter(argv[1:])
    for a in it:
        if a in ("--box", "--now", "--p"):
            opts[a] = next(it, "")
        elif a == "--json" and verb == "score":
            opts[a] = "yes"
        elif a.startswith("--"):
            return usage()
        else:
            words.append(a)
    if not opts.get("--box") or any(not opts[o] for o in opts):
        return usage()
    if (
        ("--p" in opts) != (verb == "wager")
        or verb == "score"
        and (words or "--now" in opts)
    ):
        return usage()
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        return refuse("not a kernel box; init first")
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return refuse(f"the record doesn't verify ({breaks[0]}); a person looks first")
    ts = opts.get("--now") or kernel.now()
    if verb == "score":
        return score(box, rows, "--json" in opts)
    if verb == "settle":
        if (
            len(words) != 2
            or not (words[0].isascii() and words[0].isdigit())
            or words[1] not in SAID
        ):
            return usage()
        return settle(box, rows, int(words[0]), SAID[words[1]], ts)
    try:
        p = float(opts["--p"])
    except ValueError:
        return usage()
    claim = " ".join(words).strip()
    if not claim or not LOW <= p <= HIGH:
        return usage()
    return wager(box, p, claim, ts)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
