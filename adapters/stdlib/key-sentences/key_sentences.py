"""key_sentences.py: the sentences the rest of your files lean on most.

    python adapters/stdlib/key-sentences/key_sentences.py --box DIR [--file PATH] [--top N] [--json]

A sentence leans on another when the two share words: each read the
kernel's way (its plain form, so "ranks" is "rank"), the common ones left
out. The sentences that the most others lean on, and that lean on each
other, stand out: TextRank's way of scoring them (Mihalcea and Tarau, 2004),
a sentence's score fed by its neighbours' in turn until the scores settle.
It quotes sentences your files hold and writes none of its own.

    key-sentences: populated, 3 of 6 sentences stand out, in 1 file
      k.md:8  The kernel never changes.  (3 times)
      k.md:3  The kernel ranks passages by content words.
      k.md:5  Add-ons use the kernel and never change it.

A sentence stands out when its score is above the average of the
sentences it leans on, near or far (two that lean only on each other score
the same, and neither stands out); at most `--top` of them are shown (5),
the best first. When no sentence shares a word with another, or each
scores the same as the rest, nothing stands out, and it says so: it never
picks one at random to have something to show.

A sentence ends with . ! or ?, and needs three words that aren't common
ones. A record of a CSV or a log, a chat line with no stop, a heading, a
code block and a table's row aren't sentences (`sentences` says how each
is told). A sentence said again, word for word but for its numbers (a
message's time, an invoice's number), is shown once, at its first place,
with how many times. Ties go to the first file and line in sorted order,
so the same files give the same answer.

`--file` reads one file of the box, by the path an answer names it with;
without it, the whole box. Past 3000 sentences it doesn't try: name a file.

It prints a report (ci/README.md, "The report contract"); `--json` gives
the same as one object. It only reads. States and exit codes: populated, 0,
sentences stand out; empty, 0, nothing does; unreachable, 42, too many
sentences to score (name a file); 2 refused.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "key-sentences"
USAGE = "usage: key_sentences.py --box DIR [--file PATH] [--top N] [--json]"
RUN_ON = 6  # lines a sentence may run on across before it ends
MIN_WORDS = 3  # a sentence's own words, the common ones left out
MOST = 3000  # sentences scored at once; past this, name a file
DAMPING = 0.85  # TextRank's, PageRank's
SETTLED = 1e-6  # the largest change in a round that counts as settled
ROUNDS = 200
SHOWN = 160  # characters of a sentence shown
FENCE = re.compile(r"(```|~~~)")  # a code block opens or closes
ITEM = re.compile(r"[-*+]\s|[\d\[]")  # a list item, or a record: a date, a [time]
END = re.compile(r"(?<=[.!?])\s+|(?<=[.!?][\"')\]])\s+")  # one ends, space after
DIGIT = re.compile(r"\d")
ENDS = re.compile(r"[.!?][\"')\]]*$")  # and the piece it ends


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


# ── sentences ───────────────────────────────────────────────────────────────
def sentences(pile: list[dict]) -> list[dict]:
    """Each sentence of the passages, with its file and the line it starts
    on. A sentence ends with . ! or ? and may run on across lines to get
    there; what a blank line, a list item, a line that opens with a digit
    or a [ (a record's date or time) or a passage's end breaks off
    first never ended, and isn't one (a record of a CSV or a log, a line of
    a chat). A heading, a code block and a table's rows aren't sentences
    either. Nor is one that runs on across more than RUN_ON lines
    before it ends: that's a run of records, not a sentence."""
    out, fenced, path = [], False, None
    for c in sorted(pile, key=lambda c: (c["path"], c["line"])):
        if c["path"] != path:  # a code block runs on across a file's passages
            fenced, path = False, c["path"]
        held: list[str] = []
        for i, line in enumerate(c["text"].splitlines()):
            bare = line.strip()
            if FENCE.match(bare):
                fenced = not fenced
            if fenced or not bare or FENCE.match(bare) or bare[:1] in "|#":
                held = []
                continue
            if ITEM.match(bare):
                held = []
            for piece in END.split(bare):
                if not piece:
                    continue
                if not held:
                    start = c["line"] + i
                held.append(piece)
                if ENDS.search(piece):
                    if c["line"] + i - start < RUN_ON:
                        out.append(sentence(c["path"], start, held))
                    held = []
    return out


def sentence(path: str, line: int, held: list[str]) -> dict:
    text = " ".join(held)
    own = [w for w in kernel.words(text) if w not in kernel.FUNCTION]
    return {"path": path, "line": line, "text": text,
            "n": len(own), "toks": frozenset(kernel.stem(w) for w in own)}  # fmt: skip


def distinct(found: list[dict]) -> list[dict]:
    """The sentences that count, each once: one said again, word for word
    but for its numbers (a message's time, an invoice's number), keeps its
    first place and counts the times."""
    seen: dict[str, dict] = {}
    for s in found:
        if s["n"] < MIN_WORDS:
            continue
        key = " ".join(w for w in kernel.words(s["text"]) if not DIGIT.search(w))
        if key in seen:
            seen[key]["times"] += 1
        else:
            seen[key] = {**s, "times": 1}
    return list(seen.values())


# ── TextRank ────────────────────────────────────────────────────────────────
def edges(found: list[dict]) -> dict[int, dict[int, float]]:
    """Each pair of sentences that share words, weighted as TextRank weighs
    them: the words they share over the logs of their lengths, so a long
    sentence doesn't win by being long."""
    index: dict[str, list[int]] = {}
    for i, s in enumerate(found):
        for t in s["toks"]:
            index.setdefault(t, []).append(i)
    out: dict[int, dict[int, float]] = {}
    for i, s in enumerate(found):
        shared: dict[int, int] = {}
        for t in s["toks"]:
            for j in index[t]:
                if j > i:
                    shared[j] = shared.get(j, 0) + 1
        for j, k in shared.items():
            w = k / (math.log10(s["n"]) + math.log10(found[j]["n"]))
            out.setdefault(i, {})[j] = w
            out.setdefault(j, {})[i] = w
    return out


def scores(links: dict[int, dict[int, float]]) -> dict[int, float]:
    """Each linked sentence's score: what its neighbours pass on, each in
    the share its link has of all theirs, a round at a time, all of a round
    from the one before, until no score moves by more than SETTLED."""
    total = {i: sum(n.values()) for i, n in links.items()}
    score = dict.fromkeys(links, 1.0)
    for _ in range(ROUNDS):
        new = {
            i: (1 - DAMPING)
            + DAMPING * sum(w / total[j] * score[j] for j, w in n.items())
            for i, n in links.items()
        }
        moved = max(abs(new[i] - score[i]) for i in links)
        score = new
        if moved <= SETTLED:
            break
    return score


def groups(links: dict[int, dict[int, float]]) -> list[list[int]]:
    """The sentences that lean on each other, near or far, each group apart:
    a group's scores average one whatever its size, so a sentence stands out
    only against its own group's."""
    out, seen = [], set()
    for i in sorted(links):
        if i in seen:
            continue
        seen.add(i)
        group, todo = [], [i]
        while todo:
            j = todo.pop()
            group.append(j)
            for k in links[j]:
                if k not in seen:
                    seen.add(k)
                    todo.append(k)
        out.append(sorted(group))
    return out


def shown(s: dict) -> str:
    text = s["text"] if len(s["text"]) <= SHOWN else s["text"][: SHOWN - 1] + "…"
    return text + (f"  ({s['times']} times)" if s["times"] > 1 else "")


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts, it = {}, iter(argv)
    for a in it:
        if a not in ("--box", "--file", "--top") or a in opts:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
        opts[a] = next(it, "")
    top = opts.get("--top", "5")
    if not opts.get("--box") or not top.isdigit() or int(top) < 1:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    try:
        pile = kernel.pile_of_box(kernel.config(box))
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return kernel.REFUSED
    if "--file" in opts:
        pile = [c for c in pile if c["path"] == opts["--file"]]
        if not pile:
            print(f"refused: the box reads no file {opts['--file']}", file=sys.stderr)
            return kernel.REFUSED
    found = distinct(sentences(pile))
    if len(found) > MOST:
        said = (f"{len(found)} sentences, more than {MOST} to score at once; "
                "name one file with --file")  # fmt: skip
        say(report(NAME, "unreachable", said, []), as_json)
        return kernel.ESCALATE
    links = edges(found)
    if not links:
        said = ("nothing stands out: fewer than two sentences of three words or more"
                if len(found) < 2 else
                f"nothing stands out: none of {len(found)} sentences shares a word with another")  # fmt: skip
        say(report(NAME, "empty", said, []), as_json)
        return kernel.ALIVE
    score = {i: round(v, 9) for i, v in scores(links).items()}
    above = [i for g in groups(links) for i in g
             if score[i] > sum(score[j] for j in g) / len(g) + SETTLED]  # fmt: skip
    if not above:
        said = (f"nothing stands out: each of {len(score)} sentences "
                "leans on the others as much as they lean on it")  # fmt: skip
        say(report(NAME, "empty", said, []), as_json)
        return kernel.ALIVE
    best = sorted(above, key=lambda i: (-score[i], i))[: int(top)]
    files = len({found[i]["path"] for i in best})
    said = (f"{len(best)} of {plural(len(found), 'sentence')} "
            f"{'stands' if len(best) == 1 else 'stand'} out, "
            f"in {plural(files, 'file')}")  # fmt: skip
    rows = [(f"{found[i]['path']}:{found[i]['line']}", shown(found[i])) for i in best]
    say(report(NAME, "populated", said, [(None, rows)]), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
