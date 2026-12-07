"""restack.py: main brought into your branches, with the conflicts this repo
knows how to settle settled by its own tools, and nothing else guessed.

    python adapters/stdlib/restack/restack.py --onto REF BRANCH [BRANCH ...]

REF is merged into each BRANCH (fetch it first: `git fetch origin main`,
then `--onto origin/main`) in a scratch worktree of its own, never in your
checkout, as one merge commit: nothing of the branch is rewritten, so
another session on the same branch keeps a checkout that still holds, and
the push is a plain one. When the merge conflicts, the files this repo makes
or only adds lines to are settled by a rule; any other conflict stops that
branch, and it is left exactly as it was:

    ADDONS.md, README.md     REF's, then made again: readme.py write; so
    readme/week.json         is the week's tags and nearest entries
    BUGS.md                  REF's, then made again: ci/bugs.py write
    CHANGELOG.md             REF's, and each entry the branch added under
                             ## Unreleased moved to a fragment of its own
                             (changes/README.md): changes/<N>.<kind>.md
                             when it ends (#N), else
                             changes/+<branch>.<kind>.md; a branch that
                             changed the file any other way stops
    FILES.md                 REF's, then made again: ci/files.py write (its
                             cuts, groups.py's order, the branch's files),
                             with what the branch wrote of each file only it
                             added
    test_contract.py         both sides' COMMANDS lines; or, when a conflict
                             is more than those, the entries either side
                             added to COMMANDS, READERS or PILE_EXTRA, with
                             imports, whole (read with ast, from the base and
                             both sides: a branch that changed anything else
                             stops)
    adapters/planned.json    REF's list, less the ideas the branch built, plus
                             any it added, by name A to Z
    any other .md file       both sides' lines, REF's first, when each side
                             only added lines where the base had none (a
                             paragraph each on an add-on's card); a side
                             that changed a line the base had stops; a
                             card's version: line is REF's, stepped after
    test_*.py                the same, two blank lines between, and parsed
    demo/*/FROZEN.json,      REF's, with what the branch changed, key by
    mutants/accepted.json    key; one value both changed differently stops
    vectors/*.json           REF's, then made again by vectors/gen.py

Once merged, ci/versions.py write steps each add-on the branch changed from
REF's version (two that took the same step merge clean), vectors/gen.py
makes the vectors again when kernel.py moved (a case that now answers what
neither side did stops), and the kernel's length and the case count are
written where the docs say them. A file a demo's freeze hashes that matched
on either side and doesn't once merged stops the branch: a new freeze is a
person's commit.

The changelog's entries move whether the merge conflicted there or not:
CHANGELOG.md only takes a release's now, and an entry written there the old
way is the one conflict every branch had with every other.

Once REF is merged in, everything on the repo's own list of what it makes
(adapters/stdlib/ci/made.py, read in the worktree) is made again, less the
one script that may go online. Then test_docs.py runs in the scratch
worktree: it is the check that catches a merge settled wrong (a tree missing
a file, a count that is off). The script left out is then asked to check,
which asks no one: a made file it would have had to go online for stops the
branch. Only when it passes is the branch moved, forward, to the
merge commit; if the branch is checked out somewhere, that checkout is moved
too, and only when it has no changes of yours. Nothing is pushed: it says
the push to make.

Exit codes, the kernel's: 0 every branch moved, or already holds REF; 42 none
needed it, or pytest isn't installed to check; 2 refused, or a branch
stopped on a conflict it has no rule for, or failed its check.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
USAGE = "usage: restack.py --onto REF BRANCH [BRANCH ...]"
HUNK = re.compile(
    r"<<<<<<< [^\n]*\n(.*?)(?:\|\|\|\|\|\|\| [^\n]*\n.*?)?=======\n(.*?)>>>>>>> [^\n]*\n",
    re.S,
)
MADE = {
    "ADDONS.md": "adapters/stdlib/readme/readme.py",
    "README.md": "adapters/stdlib/readme/readme.py",
    "adapters/stdlib/readme/week.json": "adapters/stdlib/readme/readme.py",
    "BUGS.md": "adapters/stdlib/ci/bugs.py",
}
#: where the repo keeps the one list of what it makes, and the scripts on it
#: that may go online (PyPI's dates asks PyPI for a new pin's): this never does
MAKERS = "adapters/stdlib/ci/made.py"
ONLINE = ("adapters/stdlib/ci/pypi_dates.py",)
ENTRY = re.compile(r'^\s+(?:"[\w-]+": \(|\*\*\{)')  # a COMMANDS line
CONTRACT = "adapters/stdlib/ci/test_contract.py"
DICTS = ("COMMANDS", "READERS", "PILE_EXTRA")  # test_contract.py's, added to by add-ons
BRANCH = re.compile(r"^(?P<lead>[│ ]*)[├└]── (?P<name>\S+)")


class Stop(Exception):
    """A conflict with no rule: the branch is left as it was."""


# ── the rules: text in, text out, nothing written ────────────────────────────
def hunks(text: str, combine) -> str:
    """Each conflict in `text` settled by `combine(ref_side, branch_side, rest)`,
    `rest` being the text after it. The first side is REF's, the second the
    branch's (`swap` puts a merge's sides in that order)."""
    out, at = [], 0
    for m in HUNK.finditer(text):
        out += [text[at : m.start()], combine(m.group(1), m.group(2), text[m.end() :])]
        at = m.end()
    if not out:
        raise Stop("a conflict this can't read")
    return "".join(out) + text[at:]


def changelog(text: str) -> str:
    """The branch's entries above REF's, inside ## Unreleased only."""
    top = text.find("## Unreleased")
    end = text.find("\n## ", top + 1) if top >= 0 else -1

    def combine(ref, mine, rest):
        at = len(text) - len(rest)
        if top < 0 or at < top or (end >= 0 and at > end):
            raise Stop("CHANGELOG.md conflicts outside ## Unreleased")
        return mine + ref

    return hunks(text, combine)


#: towncrier's kinds, as changes/README.md and towncrier.toml name them
KINDS = {"Added": "added", "Changed": "changed", "Deprecated": "deprecated",
         "Removed": "removed", "Fixed": "fixed", "Security": "security"}  # fmt: skip


def entries(text: str) -> list[tuple[str, str]]:
    """(heading, block) for each entry under ## Unreleased: its `- ` line and
    the indented lines that wrap it, exactly as written."""
    m = re.search(r"^## Unreleased\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    out, heading = [], ""
    for line in m.group(1).splitlines(keepends=True) if m else []:
        if line.startswith("### "):
            heading = line[4:].strip()
        elif line.startswith("- "):
            out.append((heading, line))
        elif line.startswith("  ") and line.strip() and out:
            out[-1] = (out[-1][0], out[-1][1] + line)
    return out


def bare(entry: str) -> str:
    """An entry's words, without its `- `, its wrapping or its (#N)."""
    return re.sub(r"\s*\(#\d+\)$", "", " ".join(entry.removeprefix("- ").split()))


def kept(text: str) -> list[str]:
    """The changelog's lines but headings and blank ones: a heading a branch
    added for its entries, and the blank lines around, are adding too."""
    return [x for x in text.splitlines() if x.strip() and not x.startswith("### ")]


def fragments(
    base: str, ref: str, mine: str, branch: str, held: dict[str, str]
) -> dict[str, str] | None:
    """{path: text} for each entry the branch added under ## Unreleased since
    `base`, as a fragment; `held` is changes/ as merged, {path: text}. An
    entry REF already holds, under Unreleased or as a fragment (a branch
    stacked on another pull request carries its entry), only leaves. Stops
    when the branch changed CHANGELOG.md any other way, or used a heading
    towncrier has no kind for. None when it added none: then CHANGELOG.md is
    left to the merge."""
    then = {b for _, b in entries(base)}
    new = [(h, b) for h, b in entries(mine) if b not in then]
    if not new:
        return None
    known = {bare(b) for _, b in entries(ref)} | {bare(t) for t in held.values()}
    rest = mine
    for _, block in new:
        rest = rest.replace(block, "", 1)
    if kept(rest) != kept(base):
        raise Stop("CHANGELOG.md: the branch changed more than adding entries under ## Unreleased")  # fmt: skip
    stem = "+" + branch.replace("/", "-")
    out: dict[str, str] = {}
    for heading, block in new:
        if bare(block) in known:
            continue
        if heading not in KINDS:
            raise Stop(f"CHANGELOG.md: an entry under {heading or 'no heading'!r}, which towncrier has no kind for")  # fmt: skip
        text = " ".join(block[2:].split())
        number = re.search(r"\s*\(#(\d+)\)$", text)
        text = text[: number.start()] if number else text
        name = number.group(1) if number else stem
        path, n = f"changes/{name}.{KINDS[heading]}.md", 0
        while path in held or path in out:
            n += 1
            path = f"changes/{name}.{KINDS[heading]}.{n}.md"
        out[path] = text + "\n"
    return out


def added_words(ref: str, mine: str) -> dict[str, str]:
    """What the branch wrote of the files it added, from its FILES.md, given
    REF's: a path REF's tree already has keeps REF's words, and a path the
    branch left without words has none to put back."""
    theirs = described(ref)
    return {p: w for p, w in described(mine).items() if p not in theirs and w}


def described(text: str) -> dict[str, str]:
    """Each path FILES.md's tree names, and the words on its line."""
    out, stack = {}, []
    for line in text.splitlines():
        m = BRANCH.match(line)
        if not m:
            continue
        del stack[len(m["lead"]) // 4 :]
        stack.append(m["name"].rstrip("/"))
        out["/".join(stack)] = line[m.end() :].strip()
    return out


def keep_words(text: str, keep: dict[str, str]) -> str:
    """FILES.md with each path in `keep` saying those words, at files.py's
    column: what the branch wrote of the files it added, made again over."""
    out, stack = [], []
    for line in text.split("\n"):
        m = BRANCH.match(line)
        if m:
            del stack[len(m["lead"]) // 4 :]
            stack.append(m["name"].rstrip("/"))
            words = keep.get("/".join(stack))
            if words and line[m.end() :].strip() != words:
                head = line[: m.end()]
                line = (head.ljust(30) if len(head) < 29 else head + " ") + words
        out.append(line)
    return "\n".join(out)


def contract(text: str) -> str:
    """Both sides' COMMANDS lines, REF's first."""

    def combine(ref, mine, rest):
        lines = ref.splitlines(keepends=True) + mine.splitlines(keepends=True)
        if not lines or not all(ENTRY.match(x) for x in lines):
            raise Stop("test_contract.py conflicts outside COMMANDS' lines")
        return "".join(dict.fromkeys(lines))

    return hunks(text, combine)


def parsed(text: str, side: str) -> ast.Module:
    try:
        return ast.parse(text)
    except SyntaxError as e:
        raise Stop(f"test_contract.py doesn't parse {side}: {e.msg}") from e


def tables(tree: ast.Module) -> dict[str, ast.Dict]:
    """test_contract.py's module-level dicts an add-on adds to, by name."""
    out = {}
    for node in tree.body:
        if isinstance(node, ast.AnnAssign):
            target = node.target
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        else:
            continue
        if isinstance(node.value, ast.Dict) and getattr(target, "id", "") in DICTS:
            out[target.id] = node.value
    return out


def keyed(text: str, table: ast.Dict) -> dict[str, ast.expr]:
    """A dict's entries by their key's source; a `**{...}` splat has none."""
    pairs = zip(table.keys, table.values)
    return {ast.get_source_segment(text, k): v for k, v in pairs if k is not None}


def comma(line: str, col: int) -> str:
    """`line` with a comma after its value, which ends at byte `col`, if it
    has none: an entry moved to the end of a dict must not be the last bare."""
    raw = line.encode("utf-8")
    if raw[col:].lstrip().startswith(b","):
        return line
    return (raw[:col] + b"," + raw[col:]).decode("utf-8")


def contract_entries(base: str, ref: str, mine: str) -> str:
    """REF's test_contract.py, plus the entries the branch added to COMMANDS,
    READERS or PILE_EXTRA, each whole at the end of its dict, and the imports
    it added. Two reader branches always conflict there with neither side
    holding a whole entry, so no rule on lines can settle it; this reads the
    three files instead. A branch that changed anything else stops."""
    b_tree, r_tree, m_tree = (parsed(text, side) for text, side in
                              ((base, "at the base"), (ref, "on REF"), (mine, "on the branch")))  # fmt: skip
    lines = mine.splitlines(keepends=True)
    kept = [True] * len(lines)  # the branch's lines, less what it added
    adds: dict[str, list[tuple[str, ast.expr, str]]] = {}
    b_tables, r_tables = tables(b_tree), tables(r_tree)
    for name, table in tables(m_tree).items():
        old = keyed(base, b_tables[name]) if name in b_tables else {}
        pairs = list(zip(table.keys, table.values))
        for i, (k, v) in enumerate(pairs):
            key = None if k is None else ast.get_source_segment(mine, k)
            if key is None or key in old:
                continue
            nxt = (pairs[i + 1][0] or pairs[i + 1][1]) if i + 1 < len(pairs) else None
            stop = nxt.lineno if nxt is not None else table.end_lineno
            before = pairs[i - 1][1].end_lineno if i else table.lineno
            if k.lineno <= before or v.end_lineno >= stop:
                raise Stop(f"test_contract.py: {name}'s {key} shares a line")
            first = k.lineno - 1  # 0-based, as `lines` is
            while first > before and lines[first - 1].lstrip().startswith("#"):
                first -= 1  # the comment written over it goes with it
            entry = lines[first : v.end_lineno]
            entry[-1] = comma(entry[-1], v.end_col_offset)
            kept[first : v.end_lineno] = [False] * (v.end_lineno - first)
            adds.setdefault(name, []).append((key, v, "".join(entry)))
    b_imports = {ast.get_source_segment(base, n) for n in b_tree.body
                 if isinstance(n, (ast.Import, ast.ImportFrom))}  # fmt: skip
    imports = []
    for n in m_tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)) and ast.get_source_segment(mine, n) not in b_imports:  # fmt: skip
            imports.append("".join(lines[n.lineno - 1 : n.end_lineno]))
            kept[n.lineno - 1 : n.end_lineno] = [False] * (n.end_lineno - n.lineno + 1)  # fmt: skip
    rest, was = [x for x, k in zip(lines, kept) if k], base.splitlines(keepends=True)
    if rest != was:
        at = next((i for i, (x, y) in enumerate(zip(rest, was)) if x != y),
                  min(len(rest), len(was)))  # fmt: skip
        raise Stop(
            f"test_contract.py: the branch changes its line {at + 1} at the base, "
            "not only adds entries; settle it by hand"
        )
    out = ref.splitlines(keepends=True)
    for name in adds:
        if name not in r_tables:
            raise Stop(f"test_contract.py: REF has no {name} to add to")
    for name in sorted(adds, key=lambda n: -r_tables[n].end_lineno):  # bottom first
        table, have = r_tables[name], keyed(ref, r_tables[name])
        close = table.end_lineno - 1  # 0-based: the line of the closing brace
        last = table.values[-1] if table.values else None
        if last is None or last.end_lineno > close or not out[close].lstrip().startswith("}"):  # fmt: skip
            raise Stop(f"test_contract.py: REF's {name} doesn't close on a line of its own")  # fmt: skip
        new = []
        for key, value, entry in adds[name]:
            if key not in have:
                new.append(entry)
            elif ast.dump(have[key]) != ast.dump(value):
                raise Stop(f"test_contract.py: both sides added {key} to {name}, differently")  # fmt: skip
        if new:
            out[last.end_lineno - 1] = comma(out[last.end_lineno - 1], last.end_col_offset)  # fmt: skip
            out[close:close] = new
    r_imports = [n for n in r_tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    have_imports = {"".join(out[n.lineno - 1 : n.end_lineno]) for n in r_imports}
    new = [x for x in dict.fromkeys(imports) if x not in have_imports]
    if new:
        if not r_imports:
            raise Stop("test_contract.py: REF has no import to put the branch's after")
        out[r_imports[-1].end_lineno : r_imports[-1].end_lineno] = new
    text = "".join(out)
    parsed(text, "once settled")
    return text


def planned(base: str, ref: str, mine: str) -> str:
    """REF's ideas, less those the branch took off the list (built), plus those
    it put on; by name, A to Z, as the file is kept and as ci/order.py holds
    it: a new idea left at the end passes test_docs and fails test_order."""
    try:
        b, r, m = (json.loads(x) for x in (base, ref, mine))
    except ValueError as e:
        raise Stop(f"adapters/planned.json isn't JSON on one side: {e}") from e
    names = lambda xs: {x["name"] for x in xs}  # noqa: E731
    gone, added = names(b) - names(m), [x for x in m if x["name"] not in names(b)]
    out = [x for x in r if x["name"] not in gone]
    out += [x for x in added if x["name"] not in names(out)]
    out.sort(key=lambda x: x["name"])
    return json.dumps(out, indent=1, ensure_ascii=False) + "\n"


DIFF3 = re.compile(
    r"<<<<<<< [^\n]*\n(.*?)\|\|\|\|\|\|\| [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n",
    re.S,
)


def added_both(name: str, base: str, ref: str, mine: str) -> str:
    """A Markdown file where both sides only added lines at the same place:
    REF's lines, then the branch's, a blank line between them when what
    follows is a blank line (paragraphs, not a list). Stops on any conflict
    where the base had lines there."""
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for side, text in (("ref", ref), ("base", base), ("mine", mine)):
            path = Path(tmp) / side
            path.write_text(text, encoding="utf-8")
            paths.append(str(path))
        got = subprocess.run(["git", "merge-file", "-p", "--diff3", *paths],
                             capture_output=True, text=True)  # fmt: skip
    merged = got.stdout
    if got.returncode == 0:  # it merges clean, once a card's version is REF's
        return merged
    out, at = [], 0
    for m in DIFF3.finditer(merged):
        theirs, was, ours = m.group(1), m.group(2), m.group(3)
        if was.strip():
            raise Stop(f"{name}: a side changed lines the base had; settle it by hand")
        if name.endswith(".py"):
            for side in (theirs, ours):
                try:  # a whole test or import, never lines inside a dict
                    ast.parse(side)
                except SyntaxError:
                    raise Stop(f"{name}: what a side added there isn't whole top-level code; settle it by hand") from None  # fmt: skip
            joined = code_added(theirs, ours)
        else:
            rest = merged[m.end() :]
            gap = "\n" if rest.startswith("\n") and not theirs.endswith("\n\n") else ""
            joined = theirs + gap + ours
        out += [merged[at : m.start()], joined]
        at = m.end()
    if not out:
        raise Stop(f"{name}: a conflict this can't read")
    text = "".join(out) + merged[at:]
    if name.endswith(".py"):
        try:
            ast.parse(text)
        except SyntaxError as e:
            raise Stop(f"{name}: both sides' lines, put together, don't parse ({e.msg}); settle it by hand") from e  # fmt: skip
    return text


def code_added(theirs: str, ours: str) -> str:
    """Two tests (or anything) both sides added at one place in a test file:
    REF's, then the branch's, two blank lines between, as ruff formats
    top-level code; two runs of imports go one after the other."""
    lines = [x for x in (theirs + ours).splitlines() if x.strip()]
    if not theirs.strip() or all(x.startswith(("import ", "from ")) for x in lines):
        return theirs + ours
    return theirs.rstrip("\n") + "\n\n\n" + ours.lstrip("\n")


CARD = re.compile(r"\A<!-- willow-addon\n.*?\n-->\n", re.S)
VERSION_LINE = re.compile(r"^version: .*$", re.M)


def refs_version(base: str, ref: str, mine: str) -> tuple[str, str]:
    """An add-on's card as the base and the branch have it, with REF's
    version line: two pull requests that each stepped it conflict there,
    and ci/versions.py write steps the branch's from REF's once merged."""
    card = CARD.match(ref)
    line = VERSION_LINE.search(card.group(0)) if card else None
    if line is None:
        return base, mine

    def put(text: str) -> str:
        own = CARD.match(text)
        if own is None:
            return text
        head = VERSION_LINE.sub(lambda _: line.group(0), own.group(0), count=1)
        return head + text[own.end() :]

    return put(base), put(mine)


# ── JSON kept by key, and what is made from kernel.py ────────────────────────
GONE = object()  # a key one side doesn't have


def merge3(base, ref, mine, where: str):
    """REF's value with what the branch changed since the base: a dict key by
    key, all the way down, anything else whole. Stops where both sides
    changed one value, differently."""
    if mine == base or mine == ref:
        return ref
    if ref == base:
        return mine
    if not all(isinstance(x, dict) for x in (ref, mine)):
        raise Stop(f"{where}: both sides changed it, differently; settle it by hand")
    was = base if isinstance(base, dict) else {}
    out = {}
    for k in [*ref, *(k for k in mine if k not in ref)]:
        v = merge3(was.get(k, GONE), ref.get(k, GONE), mine.get(k, GONE), f"{where} {k}")  # fmt: skip
        if v is not GONE:
            out[k] = v
    if list(ref) == sorted(ref):  # a dict kept A to Z stays so
        out = dict(sorted(out.items()))
    return out


def keyed_json(name: str, base: str, ref: str, mine: str) -> str:
    """A JSON file of dicts, REF's with what the branch added, changed or
    took out, key by key, in REF's indent: the freezes a demo keeps, the
    survivors mutants accepts."""
    try:
        b, r, m = (json.loads(x) if x.strip() else {} for x in (base, ref, mine))
    except ValueError as e:
        raise Stop(f"{name} isn't JSON on one side: {e}") from e
    indent = re.search(r"\n( +)\S", ref)
    merged = merge3(b, r, m, name)
    return json.dumps(merged, indent=len(indent.group(1)) if indent else 1, ensure_ascii=False) + "\n"  # fmt: skip


ACCEPTED = "adapters/stdlib/mutants/accepted.json"
FROZEN = re.compile(r"\Ademo/[^/]+/FROZEN\.json\Z")
TEST_FILE = re.compile(r"(?:\A|/)test_[^/]*\.py\Z")


def by_key(name: str) -> bool:
    return name == ACCEPTED or bool(FROZEN.match(name))


def blob(rev: str, path: str, cwd: Path) -> bytes | None:
    """A file's bytes at `rev`, or None where it has none."""
    got = subprocess.run(["git", "cat-file", "blob", f"{rev}:{path}"], cwd=cwd,
                         capture_output=True)  # fmt: skip
    return got.stdout if got.returncode == 0 else None


def digest(data: bytes | None) -> str | None:
    return None if data is None else hashlib.sha256(data).hexdigest()


def unfrozen(work: Path, revs: tuple[str, ...]) -> str | None:
    """A freeze the merge broke: a file a demo's FROZEN.json hashes (`files`,
    beside it; `tools_at_freeze`, from the top, where the demo's own tests
    hold them: elsewhere they are a record) that hashes so on REF or on the
    branch, and not once merged. A new freeze is a person's commit."""
    for name in git("ls-files", "demo/*/FROZEN.json", cwd=work).stdout.split():
        try:
            doc = json.loads((work / name).read_text(encoding="utf-8"))
        except ValueError:
            return f"{name} isn't JSON once merged"
        folder = Path(name).parent.as_posix()
        held = [(f"{folder}/{r}", w) for r, w in (doc.get("files") or {}).items()]
        if any("tools_at_freeze" in x.read_text(encoding="utf-8", errors="replace")
               for x in (work / folder).glob("test_*.py")):  # fmt: skip
            held += list((doc.get("tools_at_freeze") or {}).items())
        for rel, want in held:
            path = work / rel
            if digest(path.read_bytes() if path.is_file() else None) == want:
                continue
            if any(digest(blob(rev, rel, work)) == want for rev in revs):
                return f"{name}: {rel} isn't as frozen once merged; a new freeze is a person's commit"  # fmt: skip
    return None


VECTORS = ("vectors/cases.json", "vectors/kernel_tables.json", "vectors/ed25519.json")
#: per worktree, that a vectors file conflicted: made again however current it looks
REGEN: dict[Path, bool] = {}


def flat_cases(text: str) -> list[tuple[tuple[str, str], str]]:
    """cases.json's cases, ((part, what it was given), the whole case) each."""
    out = []
    for part, v in json.loads(text).get("cases", {}).items():
        groups = v.items() if isinstance(v, dict) else [("", v)]
        for sub, xs in groups:
            for x in xs:
                given = x.get("in", x) if isinstance(x, dict) else x
                out.append(((f"{part}/{sub}", json.dumps(given, sort_keys=True)), json.dumps(x, sort_keys=True)))  # fmt: skip
    return out


def vectors(work: Path, revs: tuple[str, ...]) -> bool:
    """The kernel's vectors made again by vectors/gen.py, when kernel.py isn't
    what cases.json was made from or a vectors file conflicted. A case given
    what REF or the branch gave it that now answers what neither did is a
    person's: the merged kernel decides it differently. True when made."""
    cases = work / CASES_JSON
    if not (work / "vectors" / "gen.py").is_file() or not cases.is_file():
        return False
    try:
        was_made = json.loads(cases.read_text(encoding="utf-8")).get("kernel_sha256")
    except ValueError:
        was_made = None
    forced = REGEN.pop(work, False)
    if not forced and was_made == digest((work / "kernel.py").read_bytes()):
        return False
    got = subprocess.run([sys.executable, "vectors/gen.py"], cwd=work,
                         capture_output=True, text=True)  # fmt: skip
    if got.returncode != 0:
        raise Stop(f"vectors/gen.py: {(got.stderr or got.stdout).strip()[-300:]}")
    sides: dict[tuple[str, str], set[str]] = {}
    for rev in revs:
        if (was := blob(rev, CASES_JSON, work)) is not None:
            for given, case in flat_cases(was.decode("utf-8")):
                sides.setdefault(given, set()).add(case)
    for given, case in flat_cases(cases.read_text(encoding="utf-8")):
        if given in sides and case not in sides[given]:
            raise Stop(f"vectors: a {given[0].rstrip('/')} case answers what neither side did once merged; a person's")  # fmt: skip
    return True


CASES_JSON = "vectors/cases.json"
KERNEL_LINES = re.compile(
    r"(kernel\.py\s+the whole program \(about )([\d,]+)( lines\))"
)
CASES = re.compile(r"\b([\d,]+)( (?:test )?cases)\b")


def counts(work: Path) -> None:
    """The numbers the docs say of what the merge made, as test_docs.py holds
    them: kernel.py's length in README.md and FILES.md, to the nearest ten,
    and cases.json's cases in README.md and on vectors/README.md's row."""
    kern, cases = work / "kernel.py", work / CASES_JSON
    if kern.is_file():
        n = round(len(kern.read_text(encoding="utf-8").splitlines()), -1)
        for doc in ("README.md", "FILES.md"):
            redo(work / doc, lambda x: KERNEL_LINES.sub(lambda m: f"{m[1]}{n:,}{m[3]}", x))  # fmt: skip
    if cases.is_file():
        got = json.loads(cases.read_text(encoding="utf-8")).get("cases", {}).values()
        c = sum(
            len(v) if isinstance(v, list) else sum(map(len, v.values())) for v in got
        )
        said = lambda x: CASES.sub(lambda m: f"{c:,}{m[2]}", x)  # noqa: E731
        redo(work / "README.md", said)
        redo(work / "vectors" / "README.md",
             lambda x: "\n".join(said(y) if y.startswith("| `cases.json` |") else y
                                 for y in x.split("\n")))  # fmt: skip


def redo(path: Path, change) -> None:
    """`path` rewritten by `change`, when it is there and that changes it."""
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        if (new := change(text)) != text:
            path.write_text(new, encoding="utf-8")


SETTLE = {
    "CHANGELOG.md": changelog,
    CONTRACT: contract,
}
#: made again, and what the branch wrote of its own files put back (settle)
FILES = "FILES.md"
#: per worktree, the words the branch wrote of the files only it added to
#: FILES.md, put back once files.py has made the tree again (remake)
KEEP: dict[Path, dict[str, str]] = {}


# ── git, in a scratch worktree ───────────────────────────────────────────────
def git(*argv: str, cwd: Path = ROOT, ok=(0,)) -> subprocess.CompletedProcess:
    got = subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True,
                         env={**os.environ, "GIT_EDITOR": "true"})  # fmt: skip
    if got.returncode not in ok:
        raise Stop(
            f"git {' '.join(argv[:2])}: {(got.stderr or got.stdout).strip()[:300]}"
        )
    return got


def sha(ref: str, cwd: Path = ROOT) -> str:
    """The commit `ref` names, or "" when git knows no such commit."""
    got = git(
        "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=cwd, ok=(0, 1, 128)
    )
    return got.stdout.strip() if got.returncode == 0 else ""


def swap(text: str) -> str:
    """In a merge the branch's side comes first; the rules take REF's first."""
    return HUNK.sub(
        lambda m: f"<<<<<<< REF\n{m.group(2)}=======\n{m.group(1)}>>>>>>> branch\n",
        text,
    )


def stages(work: Path, name: str) -> tuple[str, str, str]:
    """A conflicted file at the base, on REF and on the branch. In a merge the
    branch is ours (stage 2) and REF theirs (stage 3)."""
    base, mine, ref = (git("show", f":{i}:{name}", cwd=work).stdout for i in (1, 2, 3))  # fmt: skip
    return base, ref, mine


def settle(work: Path) -> list[str]:
    """Settle the merge's conflicts by the rules; the files settled. In a merge
    the branch is ours and REF theirs."""
    names = git("diff", "--name-only", "--diff-filter=U", cwd=work).stdout.split()
    unknown = [
        n
        for n in names
        if n not in MADE
        and n not in SETTLE
        and n != "adapters/planned.json"
        and not n.endswith(".md")
        and not by_key(n)
        and not TEST_FILE.search(n)
        and n not in VECTORS
    ]
    if unknown:
        raise Stop(
            f"a conflict with no rule, in {', '.join(unknown)}; settle it by hand"
        )
    for n in names:
        p = work / n
        if n in MADE:
            git("checkout", "--theirs", "--", n, cwd=work)
        elif n == FILES:
            # REF's tree, made again by files.py (remake), with what the branch
            # wrote of the files it added: a tree in groups.py's order isn't
            # merged line by line, since the two sides' order differs
            _, ref, mine = stages(work, n)
            KEEP[work] = added_words(ref, mine)
            git("checkout", "--theirs", "--", n, cwd=work)
        elif n == "adapters/planned.json":
            p.write_text(planned(*stages(work, n)), encoding="utf-8")
        elif by_key(n):
            p.write_text(keyed_json(n, *stages(work, n)), encoding="utf-8")
        elif n in VECTORS:  # REF's, then made again from the merged kernel
            REGEN[work] = True
            git("checkout", "--theirs", "--", n, cwd=work)
        elif n == CONTRACT:
            text = swap(p.read_text(encoding="utf-8"))
            try:  # both sides' COMMANDS lines, when that is all they are
                text = contract(text)
                parsed(text, "once its lines are settled")
            except Stop:  # else what each side added, each entry read whole
                try:
                    text = contract_entries(*stages(work, n))
                except Stop as why:  # else tests both sides added, as any test file
                    try:
                        text = added_both(n, *stages(work, n))
                    except Stop:
                        raise why from None
            p.write_text(text, encoding="utf-8")
        elif n in SETTLE:
            text = swap(p.read_text(encoding="utf-8"))
            p.write_text(SETTLE[n](text), encoding="utf-8")
        else:  # a Markdown file or a test file: what each side added
            base, ref, mine = stages(work, n)
            base, mine = refs_version(base, ref, mine)
            p.write_text(added_both(n, base, ref, mine), encoding="utf-8")
    return names


def listed(work: Path) -> list[str]:
    """Every script the worktree's own ci/made.py runs, in its order: the list
    is read there, never kept here, so a file main starts making is made again
    on every branch without this changing. A tree with no such list, or one
    that can't be read, has none."""
    try:
        tree = ast.parse((work / MAKERS).read_text(encoding="utf-8"))
        made = next(
            ast.literal_eval(n.value)
            for n in tree.body
            if isinstance(n, ast.Assign)
            and any(getattr(t, "id", "") == "MADE" for t in n.targets)
        )
        return [script for _, script in made]
    except (OSError, ValueError, SyntaxError, StopIteration, TypeError):
        return []


def makers(work: Path) -> list[str]:
    """The listed scripts this runs: all but the ones that may go online."""
    return [s for s in listed(work) if s not in ONLINE]


def stale(work: Path) -> str | None:
    """What a listed script this didn't run says is stale, by its own `check`,
    which reads and asks no one; None when each is current. What this did
    run it has just made, so only the others are asked."""
    for script in listed(work):
        if script not in ONLINE:
            continue
        got = subprocess.run([sys.executable, script, "check"], cwd=work,
                             capture_output=True, text=True)  # fmt: skip
        if got.returncode != 0:
            said = (got.stdout + got.stderr).strip().splitlines() or ["no output"]
            return f"{script} check: {said[-1][:300]}"
    return None


def remake(work: Path, every: bool = False) -> None:
    """The files the repo makes, made again from the cards and the tests:
    the ones settle leaves to their scripts, and with `every`, the rest of
    the repo's own list too (the lists kept A to Z, and what main adds)."""
    # FILES.md is settled by its entries, then cut again by files.py
    scripts = [*MADE.values(), "adapters/stdlib/ci/files.py"]
    for script in dict.fromkeys(scripts + (makers(work) if every else [])):
        got = subprocess.run([sys.executable, script, "write"], cwd=work,
                             capture_output=True, text=True)  # fmt: skip
        if got.returncode != 0:
            raise Stop(f"{script} write: {(got.stderr or got.stdout).strip()[:300]}")
    if keep := KEEP.pop(work, None):
        doc = work / "FILES.md"
        doc.write_text(
            keep_words(doc.read_text(encoding="utf-8"), keep), encoding="utf-8"
        )


VERSIONS = "adapters/stdlib/ci/versions.py"


def stepped(work: Path, base: str) -> bool:
    """Each add-on the branch changed stepped once from REF's version, by
    ci/versions.py write: two pull requests that each took the same step
    merge clean and leave the second owing one. True when it wrote any."""
    if not (work / VERSIONS).is_file():
        return False
    got = subprocess.run([sys.executable, VERSIONS, "write", "--base", base], cwd=work,
                         capture_output=True, text=True)  # fmt: skip
    if got.returncode != 0:
        said = ((got.stdout + got.stderr).strip().splitlines() or ["no output"])[-1]
        raise Stop(f"merged, but {VERSIONS} write: {said[:300]}; not moved")
    return bool(git("status", "--porcelain", cwd=work).stdout.strip())


def checkouts() -> dict[str, Path]:
    """Each branch checked out somewhere: its worktree."""
    out, path = {}, None
    for line in git("worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = Path(line[9:])
        elif line.startswith("branch refs/heads/") and path is not None:
            out[line[18:]] = path
    return out


def restack(branch: str, onto: str) -> tuple[int, list[str]]:
    old, base = sha(branch), sha(onto)
    if not old or not base:
        raise Stop(f"git doesn't know {branch if not old else onto}")
    if git("merge-base", "--is-ancestor", base, old, ok=(0, 1)).returncode == 0:
        return kernel.ESCALATE, [f"{branch}: already holds {onto}"]
    there = checkouts().get(branch)
    if there is not None and git("status", "--porcelain", cwd=there).stdout.strip():
        raise Stop(
            f"{there} has it checked out, with changes of yours; commit or put them away first"
        )
    scratch = Path(tempfile.mkdtemp(prefix="restack-"))
    work = scratch / "work"
    git("worktree", "add", "--detach", str(work), old)
    try:
        settled: list[str] = []
        step = git(
            "merge",
            "--no-ff",
            "-m",
            f"Merge {onto} into {branch}",
            base,
            cwd=work,
            ok=(0, 1),
        )
        if step.returncode != 0:
            if not git(
                "diff", "--name-only", "--diff-filter=U", cwd=work
            ).stdout.strip():
                raise Stop(
                    f"merge stopped without a conflict: {step.stdout.strip()[-300:]}"
                )
            settled += settle(work)
            remake(work)
            git("add", "-A", cwd=work)
            git("commit", "-q", "--no-edit", cwd=work)
        fork = git("merge-base", old, base).stdout.strip()
        log = "CHANGELOG.md"
        moved = fragments(
            *(
                git("show", f"{rev}:{log}", ok=(0, 128)).stdout
                for rev in (fork, base, old)
            ),
            branch,
            {
                p: (work / p).read_text(encoding="utf-8")
                for p in git("ls-files", "changes", cwd=work).stdout.split()
            },
        )
        if moved is not None:
            git("checkout", base, "--", log, cwd=work)
            for path, text in moved.items():
                (work / path).parent.mkdir(exist_ok=True)
                (work / path).write_text(text, encoding="utf-8")
            settled.append(f"CHANGELOG.md, {len(moved)} new entr{'y' if len(moved) == 1 else 'ies'} moved to changes/")  # fmt: skip
        revs = (base, old)
        if vectors(work, revs):
            settled.append("the kernel's vectors, made again")
        remake(work, every=True)
        counts(work)
        if git("status", "--porcelain", cwd=work).stdout.strip():
            git("add", "-A", cwd=work)
            git("commit", "-q", "--amend", "--no-edit", cwd=work)
            settled.append("the made files, made again")  # the merge commit is new
        if stepped(work, base):  # read from what is committed, so after it
            remake(work, every=True)
            git("add", "-A", cwd=work)
            git("commit", "-q", "--amend", "--no-edit", cwd=work)
            settled.append("versions stepped from REF's")
        if (said := unfrozen(work, revs)) is not None:
            raise Stop(f"merged, but {said}; not moved")
        check = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                "test_docs.py"], cwd=work, capture_output=True, text=True)  # fmt: skip
        if check.returncode != 0:
            said = (check.stdout.strip().splitlines() or ["no output"])[-1]
            if "No module named pytest" in check.stderr:
                return kernel.ESCALATE, [f"{branch}: merged, not moved: pytest isn't installed to check it"]  # fmt: skip
            raise Stop(f"merged, but test_docs.py fails ({said}); not moved")
        if (said := stale(work)) is not None:
            raise Stop(
                f"merged, but a file the repo makes is stale ({said}); not moved"
            )
        new = sha("HEAD", cwd=work)
    except Stop:
        git("merge", "--abort", cwd=work, ok=(0, 1, 128))
        raise
    finally:
        KEEP.pop(work, None), REGEN.pop(work, None)
        git("worktree", "remove", "--force", str(work), ok=(0, 128))
        shutil.rmtree(scratch, ignore_errors=True)
    if there is not None:  # clean when asked; --ff-only refuses anything but forward
        git("merge", "-q", "--ff-only", new, cwd=there)
    else:  # new holds old, so this only moves it forward
        git("update-ref", f"refs/heads/{branch}", new, old)
    said = f"; settled {', '.join(dict.fromkeys(settled))}" if settled else ""
    return kernel.ALIVE, [
        f"{branch}: {old[:8]} -> {new[:8]}, {onto} merged in{said}",
        f"  push: git push origin {branch}",
    ]


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[0] != "--onto" or any(a.startswith("-") for a in argv[2:]):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    onto, codes = argv[1], []
    for branch in dict.fromkeys(argv[2:]):
        try:
            code, lines = restack(branch, onto)
        except Stop as why:
            code, lines = kernel.REFUSED, [f"{branch}: stopped, left as it was: {why}"]
        codes.append(code)
        print("\n".join(lines), flush=True)
    if kernel.REFUSED in codes:
        return kernel.REFUSED
    return kernel.ALIVE if kernel.ALIVE in codes else kernel.ESCALATE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
