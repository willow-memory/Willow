"""memoir.py: a question a week about your life, answered in your own words
and kept, so your story is in your files. Python 3.9+.

    python adapters/stdlib/memoir/memoir.py ask    --to FOLDER [--questions FILE] [--box DIR] [--every DAYS] [--now TS] [--json]
    python adapters/stdlib/memoir/memoir.py answer --to FOLDER [--questions FILE] (--text TEXT | --file FILE) [--now TS]
    python adapters/stdlib/memoir/memoir.py skip   --to FOLDER [--questions FILE] [--now TS]

`ask` gives the next question no file in FOLDER answers, once a week, or
at the pace your list sets (a line `every: DAYS`), or every DAYS days for
this ask (0 asks now). `answer` keeps your words for it as a file of
its own in FOLDER, named for the day: `# the question`, the day, and what
you said, as you said it. `skip` keeps that you passed it by, so it isn't
asked again. FOLDER is yours, and a box can read it like any other folder.

The questions are a list, one a line (`#` lines and blank lines skipped),
or this script's own about a life. A line `then: ...` follows the question
above it: it is asked only once that one is answered, never after a skip,
and with your answer to it quoted above it. With `--box`, the passages of
that box that hold what you said there are shown too, a line each, as a
prompt for the memory (NASA's rallies, a family's letters): a sentence of
yours at a time, by the kernel's own search, and never your own answers back.

`ask` prints a report (ci/README.md, "The report contract"): populated, 42,
a question waits on you; empty, 0, every question is kept, or the next one
isn't due, and it says when. `answer` and `skip` print the file they kept.
It writes only in FOLDER, a file of its own each time, never over another;
it never writes a box or its record, and never reads the key. 2 refused.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "memoir"
USAGE = (
    "usage: memoir.py ask --to FOLDER [--questions FILE] [--box DIR] [--every DAYS] [--now TS] [--json]\n"
    "       memoir.py answer --to FOLDER [--questions FILE] (--text TEXT | --file FILE) [--now TS]\n"
    "       memoir.py skip --to FOLDER [--questions FILE] [--now TS]"
)
EVERY = 7  # days between questions, by default: a question a week
PROMPTS = 3  # passages of the box shown under a follow-up, at most
QUOTE = 200  # characters of your earlier answer quoted, at most
THEN = "then:"
PACE = "every:"

#: the questions when no list is given: a life, from the start, each
#: follow-up asked only after the one it follows is answered
LIFE = """\
Where were you born, and what is the first place you remember?
then: Who lived there with you?
What did you want to be when you were small?
Who taught you something you still use?
What was the first thing you bought with your own money?
Where did you go the first time you went far from home?
then: What do you remember about getting there?
Who was your closest friend when you were young?
then: What did the two of you do together?
What work have you done, and which did you like best?
What is a day you would live again?
What did you learn the hard way?
What do you hope people remember about you?
"""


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


# ── the questions ────────────────────────────────────────────────────────────
def questions(text: str) -> tuple[list[tuple[str, int | None]], str | None]:
    """Each question, and the place of the one it follows (None for one that
    follows nothing), or why the list can't be read."""
    out: list[tuple[str, int | None]] = []
    lead = None
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#") or s.lower().startswith(PACE):
            continue
        follows = s.lower().startswith(THEN)
        q = s[len(THEN) :].strip() if follows else s
        if not q:
            return [], f"questions line {n}: no question after {THEN}"
        if follows and lead is None:
            return [], f"questions line {n}: {THEN} follows no question"
        if any(q == x for x, _ in out):
            return [], f"questions line {n}: asked twice: {q}"
        if not follows:
            lead = len(out)
        out.append((q, lead if follows else None))
    if not out:
        return [], "no questions in the list"
    return out, None


def pace(text: str) -> tuple[int | None, str | None]:
    """The days between questions the list sets, by its line `every: DAYS`
    (`every: 3`, `every: 14 days`), or None when it sets none; or why it
    can't be read."""
    found: int | None = None
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s.lower().startswith(PACE):
            continue
        m = re.fullmatch(r"(\d+)(?:\s+days?)?", s[len(PACE) :].strip(), re.I)
        if not m:
            return None, f"questions line {n}: {PACE} is a whole number of days"
        if found is not None:
            return None, f"questions line {n}: the pace is set twice"
        found = int(m[1])
    return found, None


def kept(folder: Path) -> dict[str, dict]:
    """What FOLDER keeps, by question: the file, its day, and the answer, or
    None for a question passed by. A file is one this wrote: a .md whose
    first line is `# ` and a question, its third the day."""
    out: dict[str, dict] = {}
    for p in sorted(folder.glob("*.md")):
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        if len(lines) < 3 or not lines[0].startswith("# "):
            continue
        m = re.fullmatch(r"(Answered|Skipped) (\d{4}-\d{2}-\d{2})\.", lines[2])
        if not m:
            continue
        said = "\n".join(lines[4:]).strip() if m[1] == "Answered" else None
        out.setdefault(
            lines[0][2:].strip(), {"file": p.name, "day": m[2], "said": said}
        )
    return out


def next_one(qs: list[tuple[str, int | None]], have: dict[str, dict]) -> int | None:
    """The place of the next question to ask: the first not kept whose lead,
    if it has one, was answered (a follow-up to a skip is never asked)."""
    for i, (q, lead) in enumerate(qs):
        if q in have:
            continue
        if lead is not None and (
            qs[lead][0] not in have or have[qs[lead][0]]["said"] is None
        ):
            continue
        return i
    return None


def slug(q: str) -> str:
    """A file name's words from a question: its first six, lower case."""
    return "-".join(re.findall(r"[a-z0-9]+", q.lower())[:6]) or "question"


# ── the box: what it holds near what you said ────────────────────────────────
def prompts(box: Path, said: str, folder: Path) -> list[tuple[str, str]]:
    """The box's passages that hold what you said, a sentence at a time by
    the kernel's rank, each once, never a passage of FOLDER's own: at most
    PROMPTS, each at its line holding the most of what you said."""
    cfg = kernel.config(box)
    alias: dict = {}
    if cfg.get("words"):
        alias, _, why = kernel.read_words(Path(cfg["words"]), box)
        if why is not None:
            raise ValueError(why)
    pile = kernel.pile_of_box(cfg)
    own = {c["id"] for c in kernel.chunks(folder)}
    pile = [c for c in pile if c["id"] not in own]
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for sentence in re.split(r"[.!?\n]+", said):
        for c in kernel.rank(pile, sentence, alias):
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            n, line = best_line(c, sentence, alias)
            out.append((f"{c['path']}:{c['line'] + n}", line))
            break
        if len(out) == PROMPTS:
            break
    return out


def best_line(c: dict, sentence: str, alias: dict | None) -> tuple[int, str]:
    """The line of a passage holding the most of the sentence's content
    words, the first of equals, and how far down the passage it is."""
    want = set(kernel.words(sentence)) - kernel.FUNCTION
    lines = c["text"].splitlines()
    best, at = -1, 0
    for n, ln in enumerate(lines):
        toks = kernel.toks({"text": ln, "path": ""})
        has = sum(kernel.held_by(w, toks, alias) for w in want)
        if has > best:
            best, at = has, n
    return at, lines[at].strip() if lines else ""


def quote(text: str) -> str:
    one = " ".join(text.split())
    return one if len(one) <= QUOTE else one[: QUOTE - 1].rstrip() + "…"


# ── the commands ─────────────────────────────────────────────────────────────
def ask(
    folder: Path, qs, box: Path | None, every: int, today: date
) -> tuple[dict, int]:
    have = kept(folder)
    i = next_one(qs, have)
    answered = sum(1 for q, _ in qs if q in have and have[q]["said"] is not None)
    if i is None:
        said = f"every question kept: {answered} answered, {len(have) - answered} passed by"
        return report(NAME, "empty", said, []), kernel.ALIVE
    last = max((date.fromisoformat(k["day"]) for k in have.values()), default=None)
    if last is not None and (due := last + timedelta(days=every)) > today:
        gap = "a week" if every == EVERY else f"{every} days"
        said = f"the next question comes on {due.isoformat()}, {gap} after the last ({answered} answered)"
        return report(NAME, "empty", said, []), kernel.ALIVE
    q, lead = qs[i]
    groups: list = [(None, [(f"question {i + 1} of {len(qs)}", q)])]
    if lead is not None:
        before = have[qs[lead][0]]
        groups.append(("you said", [(before["file"], quote(before["said"]))]))
        if box is not None:
            groups.append(("in the box", prompts(box, before["said"], folder)))
    return report(
        NAME, "populated", f"question {i + 1} of {len(qs)}: {q}", groups
    ), kernel.ESCALATE


def keep(folder: Path, qs, said: str | None, today: date) -> int:
    have = kept(folder)
    i = next_one(qs, have)
    if i is None:
        print(
            "refused: every question is kept; there is none to answer", file=sys.stderr
        )
        return kernel.REFUSED
    q = qs[i][0]
    path = folder / f"{today.isoformat()}-{slug(q)}.md"
    if path.exists():
        print(
            f"refused: {path.name} is there already; nothing is written over",
            file=sys.stderr,
        )
        return kernel.REFUSED
    head = f"# {q}\n\n{'Answered' if said is not None else 'Skipped'} {today.isoformat()}.\n"
    path.write_text(
        head + (f"\n{said}\n" if said is not None else ""), encoding="utf-8"
    )
    what = "kept your answer" if said is not None else "passed by"
    print(f"{what} to question {i + 1} of {len(qs)}: {path}")
    return kernel.ALIVE


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("ask", "answer", "skip"):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    cmd, rest = argv[0], argv[1:]
    takes = {"--to", "--questions", "--now"} | {
        "ask": {"--box", "--every"},
        "answer": {"--text", "--file"},
        "skip": set(),
    }[cmd]
    opts: dict[str, str] = {}
    as_json = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--json" and cmd == "ask":
            as_json = True
            i += 1
        elif a in takes and i + 1 < len(rest) and a not in opts:
            opts[a] = rest[i + 1]
            i += 2
        else:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
    if "--to" not in opts or (
        cmd == "answer" and len({"--text", "--file"} & set(opts)) != 1
    ):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    folder = Path(opts["--to"])
    if not folder.is_dir():
        print(f"refused: not a folder: {folder}", file=sys.stderr)
        return kernel.REFUSED
    text = LIFE
    if "--questions" in opts:
        try:
            text = Path(opts["--questions"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(
                f"refused: the questions could not be read: {type(e).__name__}",
                file=sys.stderr,
            )
            return kernel.REFUSED
    qs, why = questions(text)
    if why is None:
        set_pace, why = pace(text)
    if why is not None:
        print(f"refused: {why}", file=sys.stderr)
        return kernel.REFUSED
    try:
        today = date.fromisoformat((opts.get("--now") or kernel.now())[:10])
    except ValueError:
        print(
            "refused: --now is a date, YYYY-MM-DD, or a time after it", file=sys.stderr
        )
        return kernel.REFUSED
    if cmd == "ask":
        every = EVERY if set_pace is None else set_pace
        if "--every" in opts:
            if not opts["--every"].isdigit():
                print("refused: --every is a whole number of days", file=sys.stderr)
                return kernel.REFUSED
            every = int(opts["--every"])
        box = Path(opts["--box"]) if "--box" in opts else None
        if box is not None and not (box / "kernel.json").is_file():
            print(f"refused: not a box: {box}", file=sys.stderr)
            return kernel.REFUSED
        try:
            doc, code = ask(folder, qs, box, every, today)
        except (OSError, ValueError) as e:
            print(f"refused: the box could not be read: {e}", file=sys.stderr)
            return kernel.REFUSED
        say(doc, as_json)
        return code
    said = None
    if cmd == "answer":
        if "--file" in opts:
            try:
                said = Path(opts["--file"]).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                print(
                    f"refused: the answer could not be read: {type(e).__name__}",
                    file=sys.stderr,
                )
                return kernel.REFUSED
        else:
            said = opts["--text"]
        said = said.strip()
        if not said:
            print(
                "refused: the answer is empty; to pass a question by, skip it",
                file=sys.stderr,
            )
            return kernel.REFUSED
    return keep(folder, qs, said, today)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
