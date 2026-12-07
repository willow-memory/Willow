"""impact.py: which of this repo's checks a change can reach, fast ones first.

    python adapters/stdlib/test-impact/impact.py plan [--base REF [--head REF]] [PATH ...]
    python adapters/stdlib/test-impact/impact.py run  [--base REF [--head REF]] [--narrow] [--jobs N] [PATH ...]
    python adapters/stdlib/test-impact/impact.py rows [--jobs N] [--to DIR]

The change is the paths git says differ from REF (`--base`; to `--head` when
given, else to the files as they are now, edits and new files included), and
the PATHs on the command line. `--head` must be what is checked out: the
graph and the rules read the files on disk, so another head is refused, never
planned from the wrong files. Git is asked with `git merge-base REF HEAD`
first, so a branch is compared with where it left REF, not with REF's later
commits. A PATH given by hand must exist, or be one git knew at HEAD (a file
you deleted).

`plan` says what would run, in ci.py's own terms (its gate names), and why.
`run` says the plan, then runs it in order and stops at the first gate that
fails; with `--jobs N`, N steps at a time, the longest first, each step's
output kept together, the first failure stopping the steps not yet started
(create_pr.py runs 4). The add-on test files a change reaches are cut into
up to four steps by their past times, so they run side by side too. With
`--narrow`, a plan that would widen to every gate leaves every
gate to CI, which runs them anyway (here it is most of an hour; CI's
`first` job does the same), and runs the docs' checks and what the rest
of the change reaches, as it would without the path that widened it:
ruff.toml changed with an add-on still runs that add-on's tests under the
guard. Neither replaces the full run: both end by saying it still runs after,
and how.

How a path is placed:

  - the import graph: every .py file of the repo is parsed with `ast`; an edge
    is an `import`, or a string naming a .py file (`HERE / "stale_answers.py"`, how the
    tests load an add-on's script). A test file that can reach a changed file
    through those edges runs. test_contract.py names every add-on's script, so
    it is left out of the graph and placed by the rules below instead.
  - a few rules for what the graph cannot see:
      add-on folder            its tests; test_contract.py narrowed to it
                               (WILLOW_ONLY=name); its mutants when its code
                               changed; ruff on its changed .py files
      test_contract.py         the whole of it; when only rows of its
                               COMMANDS changed (an add-on added, as each
                               new one is), narrowed to the add-ons those
                               rows name, as their own folders are, and of
                               the tests that come to it by import, those
                               the rows record says read those rows (below)
      any change at all        test_docs.py (FILES.md, README counts, the
                               generated lists, the law's citations);
                               test_docs_fires.py too when a docs test changed
      kernel.py, ruff.toml     everything
      constitution/            its tests and the coverage report
      vectors/                 its tests, and every port
      ports/NAME/              ports:NAME
      demo/NAME/               demo:NAME
      demo/bernadette/, or the code of an add-on its stack.py runs
                               demo:stack too
      adapters/deps/NAME/      deps:NAME and deps:NAME@floor
      adapters/stdlib/github/, .github/ (not workflows)
                               tests:strip
      *.md, LICENSE, CITATION.cff, adapters/planned.json
                               test_docs.py, which is always there
  - anything else (a workflow, .gitignore, a test file in no gate): it says
    "couldn't place PATH: running everything", and everything is every gate
    of ci.py, in memory, with no record written. It never shrinks silently.

The rows record (rows.json, made by `rows`): the tests that come to
test_contract.py by import, each with the rows of COMMANDS it read when it
last ran, and a hash of the .py files it reaches (all but the contract). A
change that is only rows of COMMANDS runs such a test when the record says
it read one of those rows, or every row (`*`: COMMANDS taken whole, or the
file read as text), or which rows there are (`?`) when a row was added or
taken out; and when the record doesn't know it, or the hash is no longer
its files' (its code changed since: what it reads may have too). The rest
read none of what changed, and are skipped, as is the strip test's second
run of them (a row is none of GitHub's files; the github add-on's own row
runs it whole). `rows` runs each of them, every
process it starts noting what it reads (rows/sitecustomize.py), and writes
what it saw (to DIR/rows.json with `--to`); a test that fails is left
out, so it always runs. A record
gone stale only runs more, never less; run `rows` again to make it current.

What it leaves to the full run, always: test_strip.py whole (minutes; named
only when GitHub's files or the strip test changed; a change that reaches it
by import runs only its own reached tests in the stripped copy, in seconds),
the other add-ons' mutants, and
tests that only a change somewhere else could break and no import shows.

Exit codes, the kernel's: 0 a plan printed, or every gate it ran satisfied;
42 nothing changed, or a gate it needed is unreachable here (a tool isn't
installed) and none failed; 2 refused (no change given, a ref git doesn't
know, a path outside the repo), or a gate failed.
"""

from __future__ import annotations

import ast
import concurrent.futures
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
import kernel  # noqa: E402

spec = importlib.util.spec_from_file_location("willow_ci", HERE.parent / "ci" / "ci.py")
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)

USAGE = (
    "usage: impact.py plan|run [--base REF [--head REF]] [--narrow] [--jobs N] [PATH ...]"
    " (--narrow and --jobs: run only)"
    "  (give --base, a PATH, or both); impact.py rows [--jobs N] [--to DIR]"
)
STDLIB = "adapters/stdlib/"
CONTRACT = "adapters/stdlib/ci/test_contract.py"
#: what each test that comes to the contract read of COMMANDS, and the noter
RECORD = HERE / "rows.json"
NOTER = HERE / "rows" / "sitecustomize.py"
#: runs the reached tests again in a copy without GitHub's files; a change
#: that is only rows of COMMANDS leaves it out, as no row is one of those
STRIP = "test_strip.py"
#: at most how many steps the add-on test files a change reaches are cut into
PARTS = 4


def parts_for(files: list[str]) -> int:
    """One part a minute of their past times (test-times.json), at most
    PARTS: a few quick files are one step, not four pytest startups."""
    times = json.loads(ci.TIMES.read_text(encoding="utf-8"))
    known = sorted(times.values())
    median = known[len(known) // 2] if known else 1.0
    seconds = sum(times.get(f, median) for f in files)
    return max(1, min(PARTS, len(files), int(seconds // 60) + 1))


#: the tests of the one gate that has several files and one narrow form
DOCS = ("test_docs.py", "test_docs_fires.py")
#: The demo that runs add-ons as a person would, each its own process, so the
#: import graph never sees them: what it runs is read from its own text.
STACK = "demo/bernadette/stack.py"
EVERYTHING = "everything"
FULL = "python adapters/stdlib/ci/ci.py run --box /tmp/ci-record"


# ── the change ───────────────────────────────────────────────────────────────
class Refused(Exception):
    pass


def git(*argv: str) -> str:
    got = subprocess.run(["git", *argv], cwd=ROOT, capture_output=True, text=True)
    if got.returncode != 0:
        raise Refused(f"git {' '.join(argv[:2])}: {got.stderr.strip()[:200]}")
    return got.stdout


def changed_by_git(base: str, head: str | None) -> list[str]:
    """Paths that differ from `base` (where this branch left it), to `head`, or
    to the files on disk when there is no head. New files are in; so are both
    ends of a rename. The graph and the rules read the files checked out here,
    so a head that isn't HEAD would be planned from the wrong files: an add-on
    only that head has would read as removed, and its tests left out."""
    if head and git("rev-parse", f"{head}^{{commit}}") != git("rev-parse", "HEAD"):
        raise Refused(
            f"--head {head} isn't what is checked out here; the checks are read from"
            f" the files on disk, so plan it from a checkout of {head}"
        )
    start = git("merge-base", base, head or "HEAD").strip()
    names = git(
        "diff", "--name-only", "--no-renames", "-z", start, *([head] if head else [])
    )
    out = set(names.split("\0"))
    if not head:
        out |= set(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    return sorted(n for n in out if n)


def commands_of(text: str) -> tuple[str, dict] | None:
    """(the file with its COMMANDS' rows left out, {add-on: its row as
    parsed}) for test_contract.py's text, or None when it has no COMMANDS
    written out as a dict. A `**` of rows made in code stays with the rest
    of the file, so a change to it is a change to the contract."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    for node in tree.body:
        target = node.target if isinstance(node, ast.AnnAssign) else (
            node.targets[0] if isinstance(node, ast.Assign) and len(node.targets) == 1 else None
        )  # fmt: skip
        if isinstance(target, ast.Name) and target.id == "COMMANDS" and node.value:
            if not isinstance(node.value, ast.Dict):
                return None
            rows, spread = {}, []
            for k, v in zip(node.value.keys, node.value.values):
                if k is None:  # a ** of rows made in code: kept with the rest
                    spread.append(ast.dump(v))
                elif isinstance(k, ast.Constant) and isinstance(k.value, str):
                    # each row as its parse, so a row only reflowed is the same
                    rows[k.value] = ast.dump(v)
                else:
                    return None
            lines = text.splitlines()
            rest = (
                lines[: node.lineno - 1]
                + ["COMMANDS", *spread]
                + lines[node.end_lineno :]
            )
            return "\n".join(rest), rows
    return None


def contract_rows(base: str, head: str | None) -> tuple[list[str], bool] | None:
    """(the add-ons whose rows of test_contract.py's COMMANDS were added,
    changed or taken out since `base` (where this branch left it), whether
    a row was added or taken out), when those rows are all of what changed
    in it; None when anything else in it changed, or either side can't be
    read so."""
    start = git("merge-base", base, head or "HEAD").strip()
    try:
        old = git("show", f"{start}:{CONTRACT}")
        new = (
            git("show", f"{head}:{CONTRACT}")
            if head
            else (ROOT / CONTRACT).read_text(encoding="utf-8")
        )
    except (Refused, OSError):
        return None
    names = rows_changed(old, new)
    return None if names is None else (names, keys_changed(old, new))


def rows_changed(old: str, new: str) -> list[str] | None:
    """The add-ons whose COMMANDS rows differ between two texts of
    test_contract.py, when nothing else in it does; else None."""
    was, now = commands_of(old), commands_of(new)
    if was is None or now is None or was[0] != now[0]:
        return None
    a, b = was[1], now[1]
    return sorted(n for n in a.keys() | b.keys() if a.get(n) != b.get(n))


def keys_changed(old: str, new: str) -> bool:
    """Whether a row of COMMANDS was added or taken out (not only changed)."""
    was, now = commands_of(old), commands_of(new)
    return bool(was and now and set(was[1]) != set(now[1]))


# ── the rows record ──────────────────────────────────────────────────────────
def contract_users(graph) -> list[str]:
    """The test files that come to test_contract.py by import, but the
    contract itself and the strip test (which runs the others again)."""
    return sorted(
        t for t in graph.reach({CONTRACT}) if is_test(t) and t not in (CONTRACT, STRIP)
    )


def inputs_of(graph, test: str) -> str:
    """A hash of the .py files `test` reaches by import, all but the
    contract: while it holds, the test asks COMMANDS what it asked before."""
    seen, todo = {test, CONTRACT}, [test]  # the contract met, never walked
    while todo:
        for d in graph.needs.get(todo.pop(), ()):
            if d not in seen:
                seen.add(d)
                todo.append(d)
    h = hashlib.sha256()
    for f in sorted(seen - {CONTRACT}):
        at = ROOT / f
        h.update(
            f.encode() + b"\0" + (at.read_bytes() if at.is_file() else b"") + b"\0"
        )
    return h.hexdigest()[:16]


def the_record(path: Path = RECORD) -> dict:
    """{test: {inputs, rows}} from rows.json; {} when there is none."""
    try:
        got = json.loads(path.read_text(encoding="utf-8"))["tests"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return got if isinstance(got, dict) else {}


#: why a test runs when the record can't say what it reads
UNKNOWN = ("not in the rows record", "its code changed since the rows record")
REMAKE = "python adapters/stdlib/test-impact/impact.py rows --jobs 4"


def needs_rows(entry, inputs: str, rows: list[str], keys: bool) -> str | None:
    """Why a test that comes to the contract runs for a change of these
    rows (`keys`: one was added or taken out), or None: it read none."""
    if not isinstance(entry, dict) or not isinstance(entry.get("rows"), list):
        return UNKNOWN[0]
    if entry.get("inputs") != inputs:
        return UNKNOWN[1]
    read = set(entry["rows"])
    if "*" in read:
        return "reads every row"
    if keys and "?" in read:
        return "reads which rows there are"
    hit = sorted(read & set(rows))
    return "reads " + ", ".join(hit) if hit else None


def said_rows(read: list[str]) -> str:
    if "*" in read:
        return "every row"
    named = [r for r in read if r != "?"]
    return ", ".join(
        (["which rows there are"] if "?" in read else []) + (named or ["no row"])
    )


def record_rows(jobs: int, to: Path) -> int:
    """Run each test that comes to the contract with the noter loaded, and
    write what each read to `to` (rows.json)."""
    graph = Graph(repo_pythons())

    def one(test: str) -> tuple[str, int, list[str]]:
        with tempfile.TemporaryDirectory() as log:
            env = dict(os.environ)
            env["PYTHONPATH"] = os.pathsep.join(
                p for p in (str(NOTER.parent), env.get("PYTHONPATH", "")) if p
            )
            env.update(WILLOW_ROWS_LOG=log, WILLOW_ROWS_NOTED=str(NOTER),
                       PYTHONDONTWRITEBYTECODE="1")  # fmt: skip
            got = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test],
                cwd=ROOT, env=env, capture_output=True, text=True,
            )  # fmt: skip
            read = {r for f in Path(log).iterdir()
                    for r in f.read_text(encoding="utf-8").split()}  # fmt: skip
            return test, got.returncode, sorted(read)

    users = contract_users(graph)
    print(f"the rows record: {len(users)} test files come to {CONTRACT}")
    tests = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for test, code, read in pool.map(one, users):
            if code not in (0, 5):  # 5: pytest collected nothing
                print(f"  {test}: failed (exit {code}); left out, so it always runs")
                continue
            tests[test] = {"inputs": inputs_of(graph, test), "rows": read}
            print(f"  {test}: {said_rows(read)}")
    to.write_text(json.dumps({"tests": tests}, indent=1, sort_keys=True) + "\n",
                      encoding="utf-8")  # fmt: skip
    print(f"written: {os.path.relpath(to, ROOT)}")
    return kernel.ALIVE if len(tests) == len(users) else kernel.ESCALATE


def by_hand(arg: str) -> str:
    """A PATH as the repo names it (slashes, relative to the root)."""
    path = Path(arg)
    path = path if path.is_absolute() else Path.cwd() / path
    try:
        rel = Path(os.path.normpath(path)).relative_to(ROOT)
    except ValueError:
        raise Refused(f"{arg} is outside the repo") from None
    rel = rel.as_posix()
    known = subprocess.run(["git", "cat-file", "-e", f"HEAD:{rel}"], cwd=ROOT,
                           capture_output=True).returncode == 0  # fmt: skip
    if not (ROOT / rel).exists() and not known:
        raise Refused(f"{arg} is not a file here, and git never knew it")
    if (ROOT / rel).is_dir():
        raise Refused(f"{arg} is a folder; name the files that changed")
    return rel


# ── the import graph ─────────────────────────────────────────────────────────
STDLIB_NAMES = getattr(sys, "stdlib_module_names", frozenset())


def repo_pythons() -> list[str]:
    """Every .py file git tracks or would, relative to the root, sorted."""
    names = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return sorted(
        n for n in names.split("\0") if n.endswith(".py") and (ROOT / n).is_file()
    )


class Graph:
    """`needs[a]` is the set of repo files `a` imports or names; `names[a]` is
    every module name and .py file name it mentions, resolved or not (so a
    file that was deleted is still found by what pointed at it)."""

    def __init__(self, files: list[str]):
        self.files = set(files)
        self.by_name: dict[str, list[str]] = {}
        for f in files:
            self.by_name.setdefault(Path(f).name, []).append(f)
        self.needs: dict[str, set[str]] = {}
        self.names: dict[str, set[str]] = {}
        for f in files:
            self.needs[f], self.names[f] = self.scan(f)
        # test_contract.py names every add-on's script, so a path through it
        # would join them all: it has no edges, and the rules place it
        self.needs[CONTRACT] = set()
        self.users: dict[str, set[str]] = {f: set() for f in files}
        for f, deps in self.needs.items():
            for d in deps:
                self.users[d].add(f)

    def exists(self, *parts: str) -> list[str]:
        """The repo file for a dotted path: a/b.py, or a/b/__init__.py."""
        base = "/".join(parts)
        return [c for c in (f"{base}.py", f"{base}/__init__.py") if c in self.files]

    def module(self, src: str, level: int, mod: str, asked: list[str]) -> set[str]:
        parts = mod.split(".") if mod else []
        here = Path(src).parent
        out: set[str] = set()
        if level:
            up = here
            for _ in range(level - 1):
                up = up.parent
            bases = [up.as_posix()]
        else:
            bases = [""]  # from the root: adapters.stdlib.x
        for b in bases:
            pre = [b] if b not in ("", ".") else []
            out.update(self.exists(*pre, *parts))
            for n in asked:
                out.update(self.exists(*pre, *parts, n))
        if not level and len(parts) == 1:
            # `import x` with a folder put on sys.path: the file's own folder
            # first, else any file by that name (but never a stdlib module's name)
            near = self.exists(
                *([here.as_posix()] if str(here) != "." else []), parts[0]
            )
            if near:
                out.update(near)
            elif parts[0] not in STDLIB_NAMES:
                out.update(self.by_name.get(f"{parts[0]}.py", []))
        return out

    def named(self, src: str, text: str) -> set[str]:
        """The repo files a string like "stale_answers.py" or "ci/ci.py" points at."""
        name = Path(text).name
        if "/" in text:
            return {
                f
                for f in self.by_name.get(name, [])
                if ("/" + f).endswith("/" + text.lstrip("/"))
            }
        near = (Path(src).parent / name).as_posix()
        if near in self.files:
            return {near}
        return set(self.by_name.get(name, []))

    def scan(self, src: str) -> tuple[set[str], set[str]]:
        try:
            tree = ast.parse((ROOT / src).read_text(encoding="utf-8"))
        except (SyntaxError, ValueError, UnicodeDecodeError):
            return set(), set()  # ruff reports a file that doesn't parse
        needs, names = set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    names.add(a.name.split(".")[-1])
                    needs |= self.module(src, 0, a.name, [])
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                asked = [a.name for a in node.names]
                names.update(mod.split(".")[-1:] + asked)
                needs |= self.module(src, node.level, mod, asked)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = node.value
                if (
                    text.endswith(".py")
                    and len(text) < 120
                    and not set(" \n\t") & set(text)
                ):
                    names.add(Path(text).stem)
                    needs |= self.named(src, text)
        needs.discard(src)
        return needs, names

    def reach(self, seeds: set[str]) -> set[str]:
        """Every file that, through imports and named files, comes to a seed."""
        out, todo = set(seeds), sorted(seeds)
        while todo:
            f = todo.pop()
            for u in self.users.get(f, ()):
                if u not in out:
                    out.add(u)
                    todo.append(u)
        return out

    def seeds_for(self, path: str) -> set[str]:
        """The graph's start for a changed .py: itself if it is here, and, if it
        is gone, every file that named it."""
        if path in self.files:
            return {path}
        stem = Path(path).stem
        return {f for f, n in self.names.items() if stem in n}


def is_test(path: str) -> bool:
    name = Path(path).name
    return name.startswith("test_") and name.endswith(".py")


# ── the plan ─────────────────────────────────────────────────────────────────
def addon_of(path: str) -> str | None:
    if path.startswith(STDLIB) and path.count("/") >= 3:
        return path.split("/")[2]
    return None


def deps_of(path: str) -> str | None:
    if path.startswith("adapters/deps/") and path.count("/") >= 3:
        return path.split("/")[2]
    return None


def stacked() -> set[str]:
    """The add-ons demo:stack runs, by folder name, as stack.py names them."""
    f = ROOT / STACK
    text = f.read_text(encoding="utf-8") if f.is_file() else ""
    return set(re.findall(r'(?:STD|"deps") / "([\w-]+)"', text))


def under(path: str, folder: str) -> str | None:
    """NAME for folder/NAME/... (a file straight in `folder` has no name)."""
    if path.startswith(folder) and path.count("/") > folder.count("/"):
        return path[len(folder) :].split("/")[0]
    return None


def demo_gates(path: str, person: str) -> list[str]:
    """The demo gates a path under demo/PERSON/ reaches: PERSON's make_life
    check when there is one, and each of ci.demo_tests() whose target holds the
    path (demo/johnson's tests are demo:share, not demo:johnson). A folder with
    neither is still named demo:PERSON, which the plan says is no gate."""
    got = [f"demo:{person}"] if person in ci.people() else []
    got += [g for g, t, _ in ci.demo_tests() if path == t or path.startswith(t + "/")]
    return got or [f"demo:{person}"]


class Plan:
    """What to run, by ci.py gate, and why. `steps` is built by `make`."""

    def __init__(self, changed: list[str]):
        self.changed = changed
        self.why: dict[str, list[str]] = {p: [] for p in changed}
        self.widen: list[str] = []
        self.lint: list[str] = []
        self.own: set[str] = set()  # test files for tests:adapters
        self.narrow: list[str] = []  # add-ons, for test_contract.py narrowed
        self.strip_reached = False  # test_strip.py reached by import only
        self.contract_whole = False
        self.docs_fire = False
        self.gates: list[str] = []  # whole ci gates, by name
        self.mutants: list[str] = []
        self.dependents: dict[str, list[str]] = {}

    def gate(self, name: str, path: str, why: str) -> None:
        """Whole gate `name`; `path` is the changed path that asked for it, or a
        test the graph reached (which is said once, not under a path)."""
        if name not in self.gates:
            self.gates.append(name)
        if path in self.why:
            self.say(path, why)

    def say(self, path: str, why: str) -> None:
        if why not in self.why[path]:
            self.why[path].append(why)


#: the one demo test that is a gate of its own, beside its person's
TEODORA_WORDS = "demo/teodora/test_words.py"


def place(
    changed: list[str],
    graph: Graph,
    rows: list[str] | None = None,
    keys: bool = False,
    record: dict | None = None,
) -> Plan:
    """The plan for these paths. `rows`, when given, says the change to
    test_contract.py is only rows of its COMMANDS, for these add-ons (`keys`:
    a row was added or taken out); `record` is the rows record, which says
    which of the tests that read COMMANDS read those rows."""
    plan = Plan(changed)
    stdlib_dirs = {
        p.name for p in (ROOT / "adapters" / "stdlib").iterdir() if p.is_dir()
    }
    targets = set(ci.mutant_targets())
    seeds: set[str] = set()
    kept: set[str] = set()  # tests the rows record keeps, beside the graph's
    stack = stacked()
    for p in changed:
        py = p.endswith(".py")
        if py and (ROOT / p).is_file():
            plan.lint.append(p)
        name = addon_of(p)
        if p == "kernel.py" or p == "ruff.toml":
            plan.widen.append(f"{p} is imported by, or sets the rules for, everything")
            plan.say(p, "everything")
            continue
        if p.startswith(".github/workflows/") or p in (
            ".gitignore", ".gitattributes", ".editorconfig",
        ):  # fmt: skip
            plan.widen.append(f"couldn't place {p}")
            plan.say(p, "couldn't place it")
            continue
        if p == CONTRACT and rows is not None:
            # a row is how the contract runs one add-on: its narrowed run
            # holds that row, and the checks of COMMANDS as a whole (#407)
            plan.say(
                p,
                "only rows of COMMANDS: "
                + (", ".join(rows) or "none in what they run"),
            )
            for n in rows:
                if n not in stdlib_dirs:
                    plan.say(p, f"add-on {n} (removed)")
                elif n not in plan.narrow:
                    plan.narrow.append(n)
            # of what reads COMMANDS, the tests that read these rows (#407)
            users = contract_users(graph)
            stale = 0
            for t in users:
                why = needs_rows((record or {}).get(t), inputs_of(graph, t), rows, keys)
                if why:
                    kept.add(t)
                    plan.say(p, f"{t}: {why}")
                    stale += why in UNKNOWN
            plan.say(p, f"{len(users) - len(kept)} of the {len(users)} tests that"
                        " read COMMANDS read none of these rows (rows.json)")  # fmt: skip
            if stale:  # each runs, so it is only slower: said, so it is made again
                plan.say(p, f"{stale} of them the rows record can't vouch for, so"
                            f" they run: {REMAKE} makes it again")  # fmt: skip
            # the strip test runs these again in a copy without GitHub's
            # files, which no row is: but the github add-on's own row
            if "github" in rows:
                plan.gate(
                    "tests:strip",
                    p,
                    "the github add-on's row: the strip test removes it",
                )
            continue
        if p == CONTRACT:
            plan.contract_whole = True
            plan.say(p, "test_contract.py, whole")
        if py and not is_test(p) and (name or deps_of(p)) in stack:
            plan.gate("demo:stack", p, f"{STACK} runs it")
        if name:
            gone = name not in stdlib_dirs
            if name not in plan.narrow:
                plan.narrow.append(name)
            plan.say(p, f"add-on {name}" + (" (removed)" if gone else ""))
            if not gone:
                folder = ROOT / "adapters" / "stdlib" / name
                plan.own.update(
                    t.relative_to(ROOT).as_posix() for t in folder.rglob("test_*.py")
                )
                plan.own.discard(CONTRACT)  # narrowed below, or whole if it changed
            if py and not is_test(p) and name in targets and name not in plan.mutants:
                plan.mutants.append(name)
        elif dep := deps_of(p):
            if (ROOT / "adapters" / "deps" / dep).is_dir():
                plan.gate(f"deps:{dep}", p, f"add-on {dep} (deps)")
                plan.gate(f"deps:{dep}@floor", p, f"add-on {dep} (deps)")
            else:  # moved or removed: ci.py has no gate by that name now
                plan.say(p, f"add-on {dep} (deps, removed)")
        elif p.startswith("constitution/"):
            plan.gate("tests:constitution", p, "constitution/")
            plan.gate("tests:coverage", p, "constitution/")
        elif p.startswith("vectors/"):
            plan.gate("tests:vectors", p, "vectors/")
            for port in ci.PORTS:
                plan.gate(f"ports:{port}", p, "vectors/")
        elif port := under(p, "ports/"):
            plan.gate(f"ports:{port}", p, f"ports/{port}")
        elif p.startswith("ui/") and not p.endswith(".md"):
            plan.gate("tests:ui", p, "ui/, willow's own UI")
        elif person := under(p, "demo/"):
            for name in demo_gates(p, person):
                plan.gate(name, p, f"demo/{person}")
            if p == TEODORA_WORDS:
                plan.gate("demo:teodora-words", p, "its own test")
            if p.startswith(STACK.rsplit("/", 1)[0] + "/"):
                plan.gate("demo:stack", p, STACK.rsplit("/", 1)[0])
        elif p.startswith(".github/"):
            plan.gate("tests:strip", p, ".github/ (strip removes it)")
        elif p in ("test_kernel.py",):
            plan.gate("tests:kernel", p, "its own tests")
        elif p == "test_strip.py":
            plan.gate("tests:strip", p, "its own tests")
        elif p in DOCS:
            plan.docs_fire = True
            plan.say(p, "a docs test")
        elif p.endswith(".md") or p in (
            "LICENSE",
            "CITATION.cff",
            "adapters/planned.json",
        ):
            plan.say(p, "docs")
        else:
            plan.widen.append(f"couldn't place {p}")
            plan.say(p, "couldn't place it")
        if name == "github":
            plan.gate("tests:strip", p, "the strip test removes GitHub's files")
        if py:
            seeds |= graph.seeds_for(p)
    # the graph: every test that comes to a changed file
    reached = graph.reach(seeds) | kept
    for t in sorted(f for f in reached if is_test(f) and f != CONTRACT):
        if t.startswith(STDLIB):
            plan.own.add(t)
        elif t == "test_kernel.py":
            plan.gate("tests:kernel", t, "reached by import")
        elif t in DOCS:
            plan.docs_fire = plan.docs_fire or t == "test_docs_fires.py"
        elif t == "test_strip.py":
            # what it reaches is ci.py's, not GitHub's: the change's own tests
            # in the stripped copy, not every add-on's again (17 minutes)
            plan.strip_reached = True
        elif t.startswith("constitution/"):
            plan.gate("tests:constitution", t, "reached by import")
        elif t.startswith("vectors/"):
            plan.gate("tests:vectors", t, "reached by import")
        elif t.startswith(STACK.rsplit("/", 1)[0] + "/"):
            plan.gate("demo:stack", t, "reached by import")  # its tests are that gate
        elif t.startswith("ui/"):
            plan.gate("tests:ui", t, "reached by import")
        elif t == TEODORA_WORDS:
            plan.gate("demo:teodora-words", t, "reached by import")
        elif person := under(t, "demo/"):
            for name in demo_gates(t, person):
                plan.gate(name, t, "reached by import")
        elif t.startswith("adapters/deps/"):
            dep = deps_of(t)
            plan.gate(f"deps:{dep}", t, "reached by import")
            plan.gate(f"deps:{dep}@floor", t, "reached by import")
        elif named := [g for g, target, _ in ci.demo_tests() if t == target]:
            for name in named:  # a demo's test straight in demo/: demo:novelty
                plan.gate(name, t, "reached by import")
        else:
            plan.widen.append(f"couldn't place the test {t}")
    for p in changed:
        if p.endswith(".py") and not is_test(p):
            users = sorted(
                u
                for u in graph.reach(graph.seeds_for(p))
                if is_test(u) and u != CONTRACT
            )
            plan.dependents[p] = users
    return plan


#: ci.py's gates, in its order, for sorting the plan the way ci would
def steps(plan: Plan, gates: list):
    """[(gate, what, how-to-say-it, callable)] for a plan that is not wide.
    Cheap and close to the change first; the gates ci.py runs whole last.
    `gates` is ci.gates(), asked for once."""
    every = {g: how for _, g, how in gates}
    out = []
    if plan.lint:
        files = sorted(plan.lint)
        for gate, argv in (
            ("lint:check", ("check", *files)),
            ("lint:format", ("format", "--check", *files)),
        ):
            how = ci.command(
                ci.PY, "-m", "ruff", *argv, needs=lambda: ci.missing_module("ruff")
            )
            out.append((gate, f"ruff on {len(files)} changed .py file(s)",
                        " ".join(("ruff", *argv)), how))  # fmt: skip
        out.append(("lint:py39", f"py39.py on {len(files)} changed .py file(s)",
                    " ".join(("py39.py check", *files)),
                    ci.command(ci.PY, "adapters/stdlib/ci/py39.py", "check", *files)))  # fmt: skip
    for name in plan.narrow:
        out.append(("tests:adapters", f"test_contract.py narrowed to {name}",
                    f"WILLOW_ONLY={name} pytest {CONTRACT}", pytest_under_guard([CONTRACT], name)))  # fmt: skip
    own = sorted(plan.own)
    # cut by their past times, as ci.py cuts tests:adapters, so --jobs runs
    # them side by side: one step of 23 files was the 11 minutes of a run
    parts = [p for p in ci.chunks(own, parts_for(own)) if p] if own else []
    for k, part in enumerate(parts, 1):
        what = (f"{len(own)} test file(s) of the add-ons reached" if len(parts) == 1 else
                f"part {k} of {len(parts)} of the {len(own)} reached test files ({len(part)})")  # fmt: skip
        out.append(("tests:adapters", what, "pytest " + " ".join(part),
                    pytest_under_guard(part, None)))  # fmt: skip
    if plan.contract_whole:
        out.append(("tests:adapters", "test_contract.py, whole (it changed)",
                    f"pytest {CONTRACT}", pytest_under_guard([CONTRACT], None)))  # fmt: skip
    docs = list(DOCS if plan.docs_fire else DOCS[:1])
    out.append(("tests:docs", "FILES.md, README counts, generated lists, citations"
                + ("; each check shown to fail" if plan.docs_fire else ""),
                "pytest " + " ".join(docs),
                ci.command(*ci.PYTEST, *docs, needs=lambda: ci.missing_module("pytest"))))  # fmt: skip
    if plan.strip_reached and "tests:strip" not in plan.gates and own:
        out.append(("tests:strip", f"{len(own)} reached test file(s), in a copy without GitHub",
                    "WILLOW_STRIP_ONLY=... pytest test_strip.py -k without_github",
                    ci.command(*ci.PYTEST, "test_strip.py", "-k", "without_github",
                               env={"WILLOW_STRIP_ONLY": " ".join(own)},
                               needs=lambda: ci.missing_module("pytest"))))  # fmt: skip
    order = [g for _, g, _ in gates]
    for gate in sorted(plan.gates, key=lambda g: order.index(g) if g in order else 99):
        if gate in every:
            out.append((gate, "whole gate, as ci.py runs it", f"ci.py run: {gate}", every[gate]))  # fmt: skip
        elif group := group_of(gate):  # tests:strip is tests:strip-1 to -8
            out += [(g, f"part of {gate}, as ci.py runs it", f"ci.py run: {g}", every[g]) for g in group]  # fmt: skip
        else:
            out.append((gate, "no such gate in ci.py", "", unreachable_gate(gate)))
    for name in plan.mutants:
        out.append((f"mutants:{name}", "break its code a few ways; its tests must notice",
                    f"mutants.py run {name}", every[f"mutants:{name}"]))  # fmt: skip
    return out


def group_of(name: str) -> list[str]:
    """The gates ci.py runs for a group's name (tests:strip, its chunks), in
    its order; [] when the name is no group."""
    try:
        got = ci.select([name], [], None)
    except ValueError:
        return []
    return got if got != [name] else []


def unreachable_gate(gate: str):
    def how():
        return ci.UNREACHABLE, "", f"ci.py has no gate {gate}"

    return how


def pytest_under_guard(files: list[str], only: str | None):
    """pytest over `files` as tests:adapters runs them: under the guard, failing
    on a breach of a card's promises. `only` is WILLOW_ONLY for test_contract.py."""

    def gate():
        why = ci.missing_module("pytest")
        if why:
            return ci.UNREACHABLE, "", why
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "guard.log"
            env = ci.guarded(log)
            if only is not None:
                env["WILLOW_ONLY"] = only
            code, said = ci.run((*ci.PYTEST, *files), env=env)
            broke = ci.breaches(log)
        if broke:
            return ci.FAILING, said, f"broke its card's promises: {broke}"
        if code != 0:
            return ci.FAILING, said, f"exit {code}"
        return ci.SATISFIED, said, None

    return gate


def show(plan: Plan, source: str, gates: list) -> list[str]:
    lines = [f"{len(plan.changed)} path(s) changed ({source}):"]
    lines += [f"  {p}" for p in plan.changed]
    if plan.widen:
        lines.append("")
        lines += [f"{why}: running everything" for why in plan.widen]
        lines.append(f"  everything = every gate of ci.py ({len(gates)} of them), in memory, no record")  # fmt: skip
        return lines
    lines += ["", "Plan, in ci.py's gate names, cheapest and closest first:"]
    for i, (gate, what, cmd, _) in enumerate(steps(plan, gates), 1):
        lines.append(f"  {i}. {gate}: {what}")
        if cmd:
            lines.append(f"       {cmd}")
    lines += ["", "Why:"]
    for p in plan.changed:
        said = "; ".join(plan.why[p]) or "only by import"
        lines.append(f"  {p}: {said}")
        users = plan.dependents.get(p)
        if users:
            lines.append(f"      reached by {len(users)} test file(s)")
    return lines


def closing(whole: bool) -> list[str]:
    if whole:
        return [
            "",
            "That was every gate of ci.py, with no record. For the record:",
            f"  {FULL}",
        ]
    return [
        "",
        "This does not replace the full run: it still runs after, in CI, and here:",
        f"  {FULL}",
    ]


# ── running it ───────────────────────────────────────────────────────────────
class _ByThread:
    """stdout for steps run at once: each thread's prints kept apart, so a
    step's header and what it printed come out together when it ends."""

    def __init__(self, real):
        self.real, self.kept = real, {}

    def write(self, text):
        buf = self.kept.get(threading.get_ident())
        return buf.append(text) if buf is not None else self.real.write(text)

    def flush(self):
        self.real.flush()


def run_plan(plan: Plan, gates: list, narrow: bool = False, jobs: int = 1) -> int:
    """Every gate for a wide plan, or its steps; with `narrow`, a wide plan's
    steps too: what the rest of the change reaches. With `jobs` over 1, that
    many steps run at once (each gate runs its own processes, the mutants
    and the strip test in copies of their own), each step's output kept
    together; the first that fails stops the ones not yet started."""
    if plan.widen and not narrow:
        todo = [(g, "", "", how) for _, g, how in gates]
    else:
        todo = steps(plan, gates)
    states: list[tuple[str, str, str | None]] = []
    if jobs > 1 and len(todo) > 1:
        states = _run_at_once(todo, jobs)
    for i, (gate, what, _cmd, how) in enumerate(
        todo if jobs <= 1 or len(todo) <= 1 else []
    ):
        print(f"\n── {gate}" + (f": {what}" if what else ""), flush=True)
        state, _said, why = how()
        states.append((gate, state, why))
        if state == ci.FAILING:
            states += [(g, "not run", None) for g, *_ in todo[i + 1 :]]
            break
    print()
    for gate, state, why in states:
        print(f"{gate:<22} {state}" + (f"  ({why})" if why else ""))
    return ci.code_of([s for _, s, _ in states if s != "not run"])


def _run_at_once(todo: list, jobs: int) -> list[tuple[str, str, str | None]]:
    out = sys.stdout
    sys.stdout = shared = _ByThread(out)
    done: dict[int, tuple[str, str, str | None]] = {}
    failed = threading.Event()

    def one(i: int, gate: str, what: str, how):
        if failed.is_set():
            return i, (gate, "not run", None), ""
        shared.kept[threading.get_ident()] = buf = []
        try:
            state, _said, why = how()
        finally:
            del shared.kept[threading.get_ident()]
        if state == ci.FAILING:
            failed.set()
        head = f"\n── {gate}" + (f": {what}" if what else "") + "\n"
        return i, (gate, state, why), head + "".join(buf)

    try:
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            # the plan is cheapest first, for one at a time; at once, the
            # longest (mutants, the strip) start first, so none starts last
            order = list(enumerate(todo))[::-1]
            futures = [pool.submit(one, i, g, w, h) for i, (g, w, _c, h) in order]
            for f in concurrent.futures.as_completed(futures):
                i, state, text = f.result()
                done[i] = state
                if text:
                    out.write(text)
                    out.flush()
    finally:
        sys.stdout = out
    return [done[i] for i in range(len(todo))]


def rows_main(rest: list[str]) -> int:
    """`rows [--jobs N] [--to DIR]`."""
    opts = dict(zip(rest[::2], rest[1::2]))
    jobs_at, to_at = opts.get("--jobs", "1"), opts.get("--to")
    if (len(rest) % 2 or set(opts) - {"--jobs", "--to"} or len(opts) * 2 != len(rest)
            or not jobs_at.isdigit() or int(jobs_at) < 1
            or (to_at is not None and not Path(to_at).is_dir())):  # fmt: skip
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    try:
        to = Path(to_at) / RECORD.name if to_at else RECORD
        return record_rows(int(jobs_at), to)
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return kernel.REFUSED


#: the verbs that aren't a plan, by name
OTHER_VERBS = {"rows": rows_main}


def main(argv: list[str]) -> int:
    verb, rest = (argv[0], argv[1:]) if argv else ("", [])
    if verb in OTHER_VERBS:
        return OTHER_VERBS[verb](rest)
    base = head = None
    narrow = False
    jobs = 1
    paths: list[str] = []
    it = iter(rest)
    for a in it:
        if a == "--narrow" and verb == "run":
            narrow = True
        elif a == "--jobs" and verb == "run":
            value = next(it, "")
            if not value.isdigit() or int(value) < 1:
                print(USAGE, file=sys.stderr)
                return kernel.REFUSED
            jobs = int(value)
        elif a in ("--base", "--head"):
            value = next(it, "")
            if not value or value.startswith("-"):
                print(USAGE, file=sys.stderr)
                return kernel.REFUSED
            if a == "--base":
                base = value
            else:
                head = value
        elif a.startswith("-"):
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
        else:
            paths.append(a)
    if verb not in ("plan", "run") or (head and not base) or not (base or paths):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    try:
        changed = set(by_hand(p) for p in paths)
        if base:
            changed |= set(changed_by_git(base, head))
        got = contract_rows(base, head) if base and CONTRACT in changed else None
        rows, keys = got if got else (None, False)
        plan = (
            place(sorted(changed), Graph(repo_pythons()), rows, keys, the_record())
            if changed
            else None
        )
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return kernel.REFUSED
    source = " and ".join(
        s for s in ((f"git diff from {base}" + (f" to {head}" if head else " to now")) if base else "",
                    f"{len(paths)} by hand" if paths else "") if s)  # fmt: skip
    if not changed:
        print(f"nothing changed ({source}): nothing to run")
        print(*closing(False), sep="\n")
        return kernel.ESCALATE
    gates = ci.gates()
    print(*show(plan, source, gates), sep="\n")
    code = kernel.ALIVE
    if verb == "run" and narrow and plan.widen:
        print("\n--narrow: this change widens to every gate, which CI runs;"
              " here, the docs and what the rest of it reaches")  # fmt: skip
        return run_plan(plan, gates, narrow=True, jobs=jobs)
    if verb == "run":
        code = run_plan(plan, gates, jobs=jobs)
    print(*closing(bool(plan.widen) and verb == "run"), sep="\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
