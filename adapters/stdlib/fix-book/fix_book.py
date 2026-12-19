"""fix_book.py: each fix you allowed, kept on the record by its shape, and
tried again on the next failure of that shape before any model is asked.
Python 3.9+.

    python adapters/stdlib/fix-book/fix_book.py keep --box DIR --failure FILE --before FILE --after FILE [--where PATH] [--now TS]
    python adapters/stdlib/fix-book/fix_book.py try  --box DIR --failure FILE --code FILE [--uses FILE] [--line N] [--json] [--no-starter]

`keep` writes a `fix` row: the kind of failure (KeyError, an assert, ...)
and the change from the code before to the code after, as edits to its
tokens with a little of what stood around them. What was particular to that
failure is kept by its part in it, not its value: the key, name or attribute
the failure said was missing; the one near it that took its place; a number
scaled by what the failing assert wanted over what it got. A name standing
next to an edit is kept as any name.

`try` reads the `fix` rows of the same kind of failure, newest first, and
replays each on the code given: where every edit of a fix finds its tokens,
the code with them changed is a candidate. `--uses` is code the function
reads, for the names near a missing one. `--line N` is the line of the code
the failure is on: where an edit fits in more than one place, those in the
conditions that send a run to that line (each if, elif and while it is
under) are tried first, then the nearest. Each candidate is said with the
row it came from, or with `--json` printed as a list of {"row", "code"}.
Then, unless `--no-starter`, the starter shapes on any kind of failure:
the one-token fixes human-written fixes in popular Python projects made
most often (starter.json says whose, under what licence, and how they were
counted), at most thirty-two candidates of them, each shape's first place
before any shape's second. They are never on the record;
one you allow is kept like any other.
Nothing here runs the code: a candidate is a suggestion, and whoever asked
tests it and asks you.

Every row stands unattested, and this says so: code records and replays,
and only you approve, with `kernel.py seal`.

Exit codes, the kernel's: 0 kept, or `try` has a candidate; 42 `try` has
none; 2 refused: a record that doesn't verify, a file that can't be read or
tokenized, a change that changes no token, a bad command line.
"""

from __future__ import annotations

import ast
import difflib
import io
import json
import keyword
import re
import sys
import tokenize
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

WHO = "fix-book"
FIX = "fix"
AROUND = 1  # tokens kept on each side of an edit
MOST = 5  # candidates from one row
STARTERS = 32  # candidates from the starter shapes, all told: each shape's
# first place, and room for the second places after them
PLACES = 3  # places one starter shape is tried at, at most
STARTER = Path(__file__).resolve().with_name("starter.json")
SKIP = {tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT,
        tokenize.ENDMARKER, tokenize.ENCODING}  # fmt: skip
VALUE_OPTS = ("--box", "--failure", "--before", "--after", "--where", "--now",
              "--code", "--uses", "--line")  # fmt: skip
#: the kind of a failure: the exception's own name, after any module
#: (`netrc.NetrcParseError` is a NetrcParseError), or an assert
KIND = re.compile(
    r"^E\s+(?:(?:[A-Za-z_]\w*\.)*([A-Za-z_]\w*(?:Error|Exception|Exit))\b|(assert)\b)",
    re.M,
)
MISSING = re.compile(
    r"(?:KeyError: |NameError: name |has no attribute )['\"]([A-Za-z_][\w.-]*)['\"]"
)
ASSERT = re.compile(r"^E\s+assert (-?\d+(?:\.\d+)?) == (-?\d+(?:\.\d+)?)\s*$", re.M)
KEY = re.compile(r"""['"]([A-Za-z_][\w.-]*)['"]""")
WORD = re.compile(r"\b[A-Za-z_]\w*\b")


# ── what a failure says ─────────────────────────────────────────────────────
def kind_of(failure: str) -> str | None:
    """The failure's kind: the exception it raised, or AssertionError."""
    m = KIND.search(failure)
    if m is None:
        return None
    return m.group(1) or "AssertionError"


def missing_of(failure: str) -> str | None:
    m = MISSING.search(failure)
    return m.group(1) if m else None


def scale_of(failure: str) -> float | None:
    """What the failing assert wanted over what it got, when both are numbers."""
    m = ASSERT.search(failure)
    if m is None or float(m.group(1)) == 0:
        return None
    return float(m.group(2)) / float(m.group(1))


def near(name: str, code: str) -> list[str]:
    """The keys and names in CODE close to NAME, closest first."""
    pool = (set(KEY.findall(code)) | set(WORD.findall(code))) - {name, *keyword.kwlist}
    return difflib.get_close_matches(name, pool, n=3, cutoff=0.6)


# ── tokens ──────────────────────────────────────────────────────────────────
def tokens(code: str) -> list[tuple[int, str, int, int]]:
    """(type, text, start, end) of each token that carries meaning, with the
    character offsets of its text in CODE. Raises ValueError if it can't."""
    starts, at = [], 0
    for line in code.splitlines(keepends=True):
        starts.append(at)
        at += len(line)
    starts.append(at)
    out = []
    try:
        for t in tokenize.generate_tokens(io.StringIO(code).readline):
            if t.type in SKIP:
                continue
            a = (
                starts[t.start[0] - 1] + t.start[1]
                if t.start[0] - 1 < len(starts)
                else at
            )
            b = starts[t.end[0] - 1] + t.end[1] if t.end[0] - 1 < len(starts) else at
            out.append((t.type, t.string, a, b))
    except (tokenize.TokenError, IndentationError, SyntaxError) as e:
        raise ValueError(f"can't be tokenized: {e}") from e
    return out


def inner(text: str) -> str | None:
    """A plain string literal's value, for 'key' or "key"; else None."""
    m = re.fullmatch(r"""(['"])([^'"\\]*)\1""", text)
    return m.group(2) if m else None


def number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def written(x: float) -> str:
    return str(int(x)) if x == int(x) else repr(x)


# ── a fix, by its shape ─────────────────────────────────────────────────────
def pattern(tok: tuple, missing: str | None, wild_names: bool) -> dict:
    """What a token of the code before must be, on replay."""
    typ, text = tok[0], tok[1]
    if missing is not None and (text == missing or inner(text) == missing):
        return {"part": "missing", "quoted": text != missing}
    if typ == tokenize.NAME and wild_names and not keyword.iskeyword(text):
        return {"part": "name"}
    if typ == tokenize.NEWLINE:
        return {"part": "newline"}
    return {"part": "is", "text": text}


def shape(failure: str, before: str, after: str) -> dict:
    """The kind of failure and the edits from BEFORE to AFTER, each by its
    tokens' parts in the failure. Raises ValueError on no change."""
    kind, missing, scale = kind_of(failure), missing_of(failure), scale_of(failure)
    a, b = tokens(before), tokens(after)
    ops = difflib.SequenceMatcher(None, [t[1] for t in a], [t[1] for t in b],
                                  autojunk=False).get_opcodes()  # fmt: skip
    edits = []
    for op, i1, i2, j1, j2 in ops:
        if op == "equal":
            continue
        olds = a[i1:i2]
        old = [pattern(t, missing, False) for t in olds]
        # a number the edit scales by what the assert wanted over what it got
        for k, t in enumerate(olds):
            if t[0] == tokenize.NUMBER and scale is not None and j2 - j1 == i2 - i1:
                n, m = number(t[1]), number(b[j1 + k][1])
                if n is not None and m is not None and abs(n * scale - m) < 1e-9:
                    old[k] = {"part": "number"}
        new = []
        for k, t in enumerate(b[j1:j2]):
            ref = old[k] if k < len(old) else None
            if ref and ref["part"] == "number":
                new.append({"part": "scaled", "of": k})
            elif missing is not None and (inner(t[1]) or t[1]) in near(
                missing, before + "\n" + t[1]
            ):
                new.append({"part": "near", "quoted": inner(t[1]) is not None,
                            "quote": t[1][0] if inner(t[1]) is not None else ""})  # fmt: skip
            else:
                new.append({"part": "is", "text": t[1]})
        spaced = after[b[j1][2] : b[j2 - 1][3]] if j2 > j1 else ""
        # the failure says where a missing name is: nothing around it need fit
        around = 0 if old and all(x["part"] == "missing" for x in old) else AROUND
        edits.append({
            "before": [pattern(t, missing, True) for t in a[max(0, i1 - around) : i1]],
            "old": old,
            "after": [pattern(t, missing, True) for t in a[i2 : i2 + around]],
            "new": new,
            "spaced": spaced_of(spaced, b[j1:j2]),
        })  # fmt: skip
    if not edits:
        raise ValueError("the change changes no token")
    return {"kind": kind, "edits": edits}


def spaced_of(text: str, toks: list) -> list[str]:
    """The text between the new tokens, as it was written: len(toks)-1 gaps."""
    if not toks:
        return []
    base = toks[0][2]
    return [
        text[toks[k][3] - base : toks[k + 1][2] - base] for k in range(len(toks) - 1)
    ]


# ── replaying it ────────────────────────────────────────────────────────────
def fits(p: dict, tok: tuple, missing: str | None) -> bool:
    part = p["part"]
    if part == "missing":
        return missing is not None and (
            inner(tok[1]) == missing if p["quoted"] else tok[1] == missing
        )
    if part == "name":
        return tok[0] == tokenize.NAME and not keyword.iskeyword(tok[1])
    if part == "newline":
        return tok[0] == tokenize.NEWLINE
    if part == "number":
        return tok[0] == tokenize.NUMBER and number(tok[1]) is not None
    if part == "isnt":  # anything but this: `if` and then not already `not`
        return tok[1] != p["text"]
    return tok[1] == p["text"]


def places(edit: dict, toks: list, missing: str | None) -> list[int]:
    """Where in TOKS the edit's old tokens start, its surroundings fitting."""
    want = edit["before"] + edit["old"] + edit["after"]
    lead, out = len(edit["before"]), []
    for i in range(len(toks) - len(want) + 1):
        if all(fits(p, toks[i + k], missing) for k, p in enumerate(want)):
            out.append(i + lead)
    return out


def made(edit: dict, olds: list, missing: str | None, nears: list[str],
         scale: float | None) -> str | None:  # fmt: skip
    """The new tokens' text for this place, or None if a part can't be had."""
    parts = []
    for k, p in enumerate(edit["new"]):
        if p["part"] == "scaled":
            n = number(olds[p["of"]][1]) if p["of"] < len(olds) else None
            if n is None or scale is None:
                return None
            parts.append(written(n * scale))
        elif p["part"] == "near":
            if len(nears) != 1:
                return None
            # the quote of the string it takes the place of, where there is one
            q = (
                olds[k][1][0]
                if k < len(olds) and inner(olds[k][1]) is not None
                else p["quote"]
            )
            parts.append(f"{q}{nears[0]}{q}" if p["quoted"] else nears[0])
        else:
            parts.append(p["text"])
    gaps = edit.get("spaced") or []
    out = parts[0] if parts else ""
    for k, s in enumerate(parts[1:]):
        out += (gaps[k] if k < len(gaps) else " ") + s
    return out


def leading(code: str, line: int) -> set[int]:
    """The lines of the conditions that send a run to LINE of CODE: the test
    of each if, elif and while it is under, in its body or past it in an
    else. Empty when CODE can't be parsed."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return set()
    out: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, (ast.If, ast.While))
            and node.lineno <= line <= (node.end_lineno or node.lineno)
            and not node.test.lineno <= line <= (node.test.end_lineno or 0)
        ):
            out.update(range(node.test.lineno, (node.test.end_lineno or 0) + 1))
    return out


def replayed(
    row: dict,
    failure: str,
    code: str,
    uses: str = "",
    line: int | None = None,
    most: int | None = MOST,
) -> list[str]:
    """CODE with a kept fix replayed on it: one candidate per place its first
    edit fits, at most MOST, the nearest LINE first when it's given, every
    later edit at its first place. [] when any can't."""
    missing, scale = missing_of(failure), scale_of(failure)
    nears = near(missing, code + "\n" + uses) if missing else []
    toks = tokens(code)
    first, *rest = row["edits"]
    out = []
    where = places(first, toks, missing)
    if line is not None:
        led = leading(code, line)

        def key(i: int) -> tuple[bool, int]:
            n = code.count("\n", 0, toks[i][2]) + 1
            return n not in led, abs(n - line)

        where.sort(key=key)
    for at in where[:most]:
        spans = [(first, at)]
        for e in rest:
            p = places(e, toks, missing)
            if not p:
                return []
            spans.append((e, p[0]))
        text, ok = code, True
        for e, i in sorted(spans, key=lambda s: -s[1]):
            olds = toks[i : i + len(e["old"])]
            new = made(e, olds, missing, nears, scale)
            if new is None:
                ok = False
                break
            if olds:
                a, b = olds[0][2], olds[-1][3]
                if not new and text[a - 1 : a] == " " and text[b : b + 1] == " ":
                    b += 1  # a word taken out takes one space with it
            else:  # an insertion goes where the next token starts
                a = b = toks[i][2] if i < len(toks) else len(text)
                if re.search(r"\w$", new) and re.match(r"\w", text[a:]):
                    new += " "
            text = text[:a] + new + text[b:]
        if ok and text != code and text not in out:
            out.append(text)
    return out


# ── the command line ────────────────────────────────────────────────────────
def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def usage() -> int:
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


def parse(argv: list[str]) -> dict | None:
    o: dict = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_OPTS and i + 1 < len(argv) and a not in o:
            o[a] = argv[i + 1]
            i += 2
        elif a in ("--json", "--no-starter") and a not in o:
            o[a] = True
            i += 1
        else:
            return None
    return o


def text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"{path} can't be read ({e.__class__.__name__})") from e


def starters() -> list[dict]:
    """The starter shapes: fixes most people make, most made first."""
    try:
        doc = json.loads(STARTER.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RuntimeError(
            f"the starter shapes can't be read ({e.__class__.__name__})"
        ) from e
    return sorted(doc["shapes"], key=lambda s: -s["count"])


def fixes(box: Path) -> list[dict]:
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        raise RuntimeError("; ".join(breaks))
    return [r for r in rows if r.get("kind") == FIX and r.get("who") == WHO
            and isinstance(r.get("shape"), dict)]  # fmt: skip


def keep(box: Path, o: dict) -> int:
    failure, before, after = (
        text(o["--failure"]),
        text(o["--before"]),
        text(o["--after"]),
    )
    if kind_of(failure) is None:
        return refuse("the failure names no kind: no E line with an error or an assert")
    s = shape(failure, before, after)
    row = kernel.append(box, o.get("--now") or kernel.now(), FIX, who=WHO,
                        shape=s, where=o.get("--where"))  # fmt: skip
    n = len(s["edits"])
    print(f"fix row {row['n']} kept: a {s['kind']}, {n} edit{'' if n == 1 else 's'}")
    print("it stands unattested; only your seal approves anything")
    return kernel.ALIVE


def tried(box: Path, o: dict) -> int:
    failure, code = text(o["--failure"]), text(o["--code"])
    uses = text(o["--uses"]) if "--uses" in o else ""
    line = None
    if "--line" in o:
        if not o["--line"].isdigit() or int(o["--line"]) < 1:
            raise ValueError(
                f"--line {o['--line']} is not a line: a whole number from 1"
            )
        line = int(o["--line"])
    kind = kind_of(failure)
    got = []
    if kind is not None:
        for row in reversed(fixes(box)):
            if row["shape"].get("kind") != kind:
                continue
            for c in replayed(row["shape"], failure, code, uses, line):
                if c not in [g["code"] for g in got]:
                    got.append({"row": row["n"], "code": c})
        if "--no-starter" not in o:
            # each shape's first place before any shape's second, and no
            # shape past its third: a common shape with many places doesn't
            # crowd out the rarer ones, and a shape whose nearest place is
            # the wrong one still gets its next
            each = [
                (st, replayed(st["shape"], failure, code, uses, line, most=None))
                for st in starters()
            ]
            first, at = len(got), [0] * len(each)
            for _ in range(PLACES):
                for j, (st, cs) in enumerate(each):
                    # a place that repeats a candidate already given isn't
                    # one of its three: on to its next
                    while at[j] < len(cs) and cs[at[j]] in [g["code"] for g in got]:
                        at[j] += 1
                    if at[j] < len(cs) and len(got) - first < STARTERS:
                        got.append({"row": None, "starter": st["said"],
                                    "count": st["count"], "code": cs[at[j]]})  # fmt: skip
                        at[j] += 1
    if "--json" in o:
        print(json.dumps(got, ensure_ascii=False))
    else:
        for g in got:
            if g["row"] is None:
                print(f"from the starter shapes, {g['starter']} "
                      f"({g['count']} human fixes):\n{g['code']}")  # fmt: skip
            else:
                print(f"from row {g['row']}:\n{g['code']}")
        if not got:
            print(f"no kept fix fits this {kind or 'failure'}")
    return kernel.ALIVE if got else kernel.ESCALATE


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("keep", "try"):
        return usage()
    o = parse(argv[1:])
    need = ("--box", "--failure", "--before", "--after") if argv[0] == "keep" else (
        "--box", "--failure", "--code")  # fmt: skip
    if o is None or any(k not in o for k in need):
        return usage()
    if argv[0] == "keep" and any(
        k in o for k in ("--code", "--uses", "--line", "--json", "--no-starter")
    ):
        return usage()
    if argv[0] == "try" and any(
        k in o for k in ("--before", "--after", "--where", "--now")
    ):
        return usage()
    box = Path(o["--box"])
    if not (box / "kernel.json").is_file():
        return refuse(f"{box} is not a box: no kernel.json")
    try:
        return keep(box, o) if argv[0] == "keep" else tried(box, o)
    except (ValueError, RuntimeError) as e:
        return refuse(str(e))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
