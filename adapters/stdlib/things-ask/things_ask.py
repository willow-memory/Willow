"""things_ask.py: a model on this machine suggests whether a name after 's
is a person or a thing, and the kernel holds each for your seal.
Python 3.9+, stdlib only.

    python adapters/stdlib/things-ask/things_ask.py --box DIR --model NAME \\
        [--url URL] [--reasoning EFFORT] [--limit N] [--now TS] [--json]

people's `--things` lists what the files write as each person's, and one
shape it can't settle: a name, 's, then one capitalized word. "Mom's
Weiler" is a piano; "Pat's Helen" is a person; the line alone doesn't say
which, and people marks it to weigh. This is the rung after it. For each
such word, once, with no suggestion standing for it yet:

1. the kernel bites on the words of the line that writes it, so the
   question is on your record and the passage that holds the line is
   served; a word whose line isn't served is skipped and said, never
   guessed at;
2. the model at URL (Ollama's http://127.0.0.1:11434/v1 unless you say) is
   sent that passage, the line, and one question: is the word a person, or
   something the person has? It answers person, thing or unsure. A URL off
   this machine (anything but a loopback address or localhost) is refused
   before anything is sent;
3. person or thing goes to the kernel's door as a suggestion, `Word: Helen`
   and `Is: person`, citing the passage. unsure, or anything else, is said
   and proposed to no one: the word stays marked for you to weigh.

Nothing is settled here: a suggestion waits for your seal, and once sealed
people reads it, for every line the word is written on: a person leaves
the lists of things, a thing loses its mark. Asked through
openai-compatible's ask, at temperature 0 with its own fixed seed;
`--reasoning none|low|medium|high` asks a thinking model to think that
much. `--limit N` asks about the first N words, in people's order.

It prints a report (adapters/stdlib/ci/README.md, the report contract): the
suggestions made, the words skipped and why. Exit codes, the kernel's: 0
nothing left to ask about (empty); 42 suggestions wait on your seal, or
words were asked and none settled (populated), or the model wasn't
reachable (unreachable); 2 refused.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import ipaddress
import json
import re
import sys
import tempfile
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import kernel  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


oc = _load("willow_openai_compatible_for_things_ask",
           HERE.parent / "openai-compatible" / "openai_compatible.py")  # fmt: skip
people = _load("willow_people_for_things_ask", HERE.parent / "people" / "people.py")

NAME = "things-ask"
URL = "http://127.0.0.1:11434/v1"
SEED, CUT, OPENING = 7, 600, 30
#: lines a word is asked about, at most; they must agree
LINES = 3
#: the one job, in capitals, as rat's fix asks: "THIS IS YOUR TASK."
QUESTION = "THIS IS YOUR QUESTION."


def on_this_machine(url: str) -> bool:
    host = urllib.parse.urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


# differs on purpose: stderr too, so a refusal's reason reaches the report's row
def kernel_says(argv: list[str]) -> tuple[int, str]:
    got = io.StringIO()
    with contextlib.redirect_stdout(got), contextlib.redirect_stderr(got):
        code = kernel.main(argv)
    return code, got.getvalue()


def around(passage: dict, line: str) -> str:
    """The line with the one before it and the one after, from the passage
    that holds it: all a small model needs, and no more to mix it up."""
    rows = passage["text"].splitlines()
    at = next((i for i, r in enumerate(rows) if r.strip() == line), None)
    if at is None:
        return line
    return "\n".join(r for r in rows[max(at - 1, 0) : at + 2] if r.strip())


def messages(owner: str, word: str, line: str, passage: dict) -> list[dict]:
    """One message, in the shape every ask here has: the job in capitals,
    the question plain; the lines, labelled with where they are; and what
    the answer looks like. A few words, free form: a small model says
    "Helen is a woman" better than it picks one of two words (each model
    asked so picked the same one for every word)."""
    user = (f"{QUESTION} What is {owner}'s {word}, in the line \"{line}\"?\n\n"
            f"The lines, from {passage['where']}:\n{around(passage, line)[:CUT]}\n\n"
            f"Answer in a few words, starting \"{word} is\", and nothing else.")  # fmt: skip
    return [{"role": "user", "content": user}]


#: a word that, in "Helen is a woman", says a person
PERSON = people.KIN | frozenset(
    "person man woman men women boy girl lad lass guy bloke chap lady gentleman"
    " he she him they someone somebody neighbour neighbor colleague mate".split()
)


def answer(reply: str, word: str) -> tuple[str, str]:
    """(person, thing or unsure; what the model said): person when what
    follows "WORD is" holds a word for one ("a woman", "Jo's friend", but
    not "a person's home"); thing when it says anything else; unsure when it
    says nothing, or only a name ("Biscuit is.", "Weiler is Helen."). A
    reply that only says what it is ("A piano.") is read the same."""
    said = (reply.strip().splitlines() or [""])[0][:100]
    m = re.match(rf"(?i)\W*{re.escape(word)}\s+is\b(.*)", said)
    words = [w.strip(".,;:!?\"'()*") for w in (m.group(1) if m else said).split()]
    words = [w for w in words if w]
    if not words or all(w[:1].isupper() for w in words):
        return "unsure", said
    if any(w.lower() in PERSON for w in words if not re.search(r"['’]s$", w)):
        return "person", said
    return "thing", said


def asked(box: Path) -> set[str]:
    """The paths a suggestion already stands under, sealed or waiting."""
    out = set()
    for p in (box / "proposals").glob("*.json"):
        try:
            out.add(json.loads(p.read_text(encoding="utf-8"))["path"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def where_for(word: str) -> str:
    """The box path a word's suggestion goes under: things/<word>.txt."""
    return "things/" + word.lower() + ".txt"


def to_weigh(pile: list[dict], box: Path) -> list[list[tuple[str, dict]]]:
    """For each word people marks to weigh, its (person, people's row) a
    line, in people's order (the person, then the file): "Grandma's
    Biscuit" walked round the park and made for the bake sale is one word,
    two lines."""
    names = people.persons(pile)
    found, said = people.mentions(pile, names), people.settled(box)
    by: dict[str, list[tuple[str, dict]]] = {}
    for who in sorted(found):
        for r in people.theirs(who, found[who], names, said):
            if "weigh" in r:
                by.setdefault(r["thing"].lower(), []).append((who, r))
    return list(by.values())


def holding(served: list[dict], row: dict) -> dict | None:
    """The served passage that holds the row's line, or None."""
    for s in served:
        path, _, at = s.get("where", "").rpartition(":")
        if (
            path == row["path"]
            and at.isdigit()
            and int(at) <= row["line"]
            and row["text"] in s.get("text", "")
        ):
            return s
    return None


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


def weighed(box: Path, now: list[str], url: str, opts: dict, rows: list):
    """One word, asked about on each of its lines (LINES at most): (what
    each line was read as, [(where, said)]), and the last passage asked
    about, which a suggestion cites; or a reason it wasn't asked, a str."""
    got, passage = [], None
    for who, row in rows[:LINES]:
        owner, at = people.shown(who), f"{row['path']}:{row['line']}"
        question = " ".join(kernel.words(row["text"])[:OPENING])
        _, out = kernel_says(["bite", "--box", str(box), *now, question])
        try:
            doc = json.loads(out)
        except ValueError:
            return "the kernel refused the bite"
        passage = holding(doc.get("served", []), row)
        if passage is None:
            return f"its line at {at} wasn't served"
        reply = oc.ask_model(url, opts["--model"], messages(owner, row["thing"], row["text"], passage),
                             opts.get("--reasoning", ""), seed=SEED)  # fmt: skip
        got.append((at, *answer(reply, row["thing"])))
    return got, passage


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts = dict(zip(argv[::2], argv[1::2]))
    known = {"--box", "--model", "--url", "--reasoning", "--limit", "--now"}
    if (len(argv) % 2 or set(opts) - known or not {"--box", "--model"} <= set(opts)
            or "" in opts.values() or opts.get("--reasoning", "none") not in oc.REASONING):  # fmt: skip
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    url, now = (
        opts.get("--url", URL),
        (["--now", opts["--now"]] if opts.get("--now") else []),
    )
    if not on_this_machine(url):
        print(
            f"refused: {url} isn't on this machine; only a model here is asked",
            file=sys.stderr,
        )
        return kernel.REFUSED
    try:
        limit = int(opts.get("--limit", "0")) or None
    except ValueError:
        print("refused: --limit is a whole number", file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    pile = kernel.pile_of_box(kernel.config(box))
    standing = asked(box)
    todo = [
        rs for rs in to_weigh(pile, box) if where_for(rs[0][1]["thing"]) not in standing
    ]
    if limit:
        todo = todo[:limit]
    if not todo:
        say(report(NAME, "empty", "no word left to ask about: none is a name after 's "
                   "to weigh, or each has a suggestion", []), as_json)  # fmt: skip
        return kernel.ALIVE
    made, skipped = [], []
    for rows in todo:
        who, first = rows[0]
        owner, word = people.shown(who), first["thing"]
        at = f"{first['path']}:{first['line']}"
        try:
            got = weighed(box, now, url, opts, rows)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
            say(report(NAME, "unreachable", f"{url} didn't answer ({e.__class__.__name__}); "
                       f"{len(made)} suggested before it stopped", [("suggested", made)]), as_json)  # fmt: skip
            return kernel.ESCALATE
        if isinstance(got, str):
            skipped.append((at, f"{owner}'s {word}: {got}"))
            continue
        reads, passage = got
        kinds = {k for _, k, _ in reads}
        said = "; ".join(f"{w}: {s or '(nothing)'}" for w, _, s in reads)
        if len(kinds) != 1 or "unsure" in kinds:
            why = "unsure" if kinds == {"unsure"} else "its lines disagree"
            skipped.append((at, f"{owner}'s {word}: {why}, said {said}"))
            continue
        (kind,) = kinds
        prop = {"path": where_for(word), "data": f"Word: {word}\nIs: {kind}\n", "cites": [passage["id"]],
                "claim": oc.claim(opts["--model"], f"at {url}", oc.settings(SEED, opts.get("--reasoning", "")),
                                  f"read {owner}'s {word} as a {kind}: {said}")}  # fmt: skip
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "suggestion.jsonl"
            f.write_text(json.dumps(prop, ensure_ascii=False) + "\n", encoding="utf-8")
            _, out = kernel_says(["propose", "--box", str(box), *now, "--file", str(f)])
        if out.split()[:1] == ["pass"]:
            made.append(
                (at, f"{owner}'s {word}: a {kind}, said {said}  (waits on your seal)")
            )
        else:
            skipped.append(
                (at, f"{owner}'s {word}: the door refused it: {out.strip()[:60]}")
            )
    said = (f"{len(made)} suggestion{'s' if len(made) != 1 else ''} of {len(todo)} "
            f"word{'s' if len(todo) != 1 else ''} asked about, by {opts['--model']}")  # fmt: skip
    say(
        report(
            NAME, "populated", said, [("suggested", made), ("not suggested", skipped)]
        ),
        as_json,
    )
    return kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
