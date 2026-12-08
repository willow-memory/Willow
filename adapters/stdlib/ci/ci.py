"""ci.py: this repo's checks as verdict rows on a kernel record. Python 3.9+.

    python adapters/stdlib/ci/ci.py run    [PART|GATE ...] [--without GATE ...] [--shard K/N]
                                            [--box DIR] [--now TS]
    python adapters/stdlib/ci/ci.py verify [--box DIR]
    python adapters/stdlib/ci/ci.py show   [--box DIR]
    python adapters/stdlib/ci/ci.py needs  [PART|GATE ...]

PART is lint, tests, ports, demo, deps, mutants or tools; none means all seven.
A GATE (tests:strip) runs that one gate; --without leaves one out of what was
named; --shard K/N runs the Kth of N parts of it, so N jobs run it all between
them, each gate once. --box defaults to
.ci-record (ignored by git), and its key to the same name plus `.key`, beside
it, never in it.

Each gate runs one fixed command and is written as one `verdict` row, through
the kernel's own `append`, so the record is a kernel record and the kernel's
`verify` checks its chain. A row says:

    gate          which check, in a fixed order (GATES below)
    state         satisfied, failing or unreachable, never collapsed: a tool
                  that isn't installed is unreachable, not failing, and
                  neither is a pass
    files_sha256  every file of the repo it ran on, hashed together
    said_sha256   what the command printed, less durations and this
                  machine's paths
    python        the major.minor it ran under
    why           for a gate that didn't pass: the reason, in one line
    key           for a deps gate: the SHA-256 of what its run rests on (its
                  folder, kernel.py, ci.py, the guard, its pins, the Python)
    held          true when that gate wasn't run because the record that
                  WILLOW_HELD_RECORD names (main's, on a pull request) has a
                  satisfied verdict for it with the same key

A verdict is code's record of what happened, never a seal: its kind is always
`verdict`, it is written as `ci`, and nothing here writes a `seal` row. CI's
verdicts are draft. The merge is the person saying the tree is good enough:
the witness is not the actor (CONSTITUTION.md, CONST-0-1).

It is deterministic. The time on every row is the commit's (`--now` sets it),
and nothing the commands print that changes from run to run (how long they
took) reaches a row, so the same files run the same way give the same record,
byte for byte. `test_ci.py` holds it to that.

`needs` runs nothing: it asks each gate what it needs (a Python module, a
program on PATH) and says which this machine can run and which would come
back unreachable, in a second, where running every gate takes over an hour.
A gate that installs from the network (deps) can only be known by running
it, and is said so. It writes no record.

Exit codes, the kernel's: 0 every gate satisfied (`needs`: every gate can
run here); 42 a gate unreachable and none failing (`needs`: one would be, or
only a run can tell); 2 a gate failing, or a record that doesn't verify.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import kernel  # noqa: E402

SATISFIED, FAILING, UNREACHABLE = "satisfied", "failing", "unreachable"
WHO = "ci"
PORTS = ("java", "ts", "csharp", "go", "rust")
TOOLS = {
    "java": ("javac", "java"),
    "ts": ("node", "npm", "npx"),
    "csharp": ("dotnet",),
    "go": ("go",),
    "rust": ("cargo",),
}
PY = sys.executable
#: -rs: each skipped test's reason is printed, for `skipped` to read
PYTEST = (PY, "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider")
#: what changes between two runs of the same command on the same files
TIMING = re.compile(r"\b\d+(?:\.\d+)?\s*(?:s|ms|sec|seconds)\b")


TEMP = os.path.realpath(tempfile.gettempdir())


def steady(said: str) -> str:
    """What a command printed, less what changes from run to run: how long it
    took, where the repo sits on this machine, and the temporary folders a
    run makes (pytest numbers its own: pytest-412, pytest-413), and where
    this Python lives, which a throwaway environment changes every run."""
    said = said.replace(str(ROOT), "<repo>").replace(sys.prefix, "<python>")
    said = said.replace(TEMP, "<tmp>")
    return re.sub(r"pytest-\d+", "pytest-N", TIMING.sub("", said))


#: pytest -rs's line for skipped tests: how many, and where and why
SKIPPED = re.compile(r"^SKIPPED \[(\d+)\] (.+)$", re.M)


def skipped(said: str) -> str | None:
    """How many tests a gate's pytest skipped, and why, from -rs's lines;
    None when it skipped none. A skip is no failure, and no pass of that
    test either: the gate's state stays what it was, and its row says this
    beside it, so a check that never ran is never mistaken for one that
    held. Only what pytest was asked to report: a gate that runs pytest
    inside another program (alone, mutants) says none."""
    got = SKIPPED.findall(steady(said))
    if not got:
        return None
    reasons = "; ".join(dict.fromkeys(why.strip() for _, why in got))
    return f"{sum(int(k) for k, _ in got)} skipped: {reasons}"[:300]


def verdict_line(gate: str, state: str, why: str | None, skips: str | None) -> str:
    """One gate's verdict as `run`, `show` and cores.py print it."""
    return (
        f"{gate:<18} {state}"
        + (f"  ({why})" if why else "")
        + (f"  [{skips}]" if skips else "")
    )


# ── gates ────────────────────────────────────────────────────────────────────
def run(argv: tuple, cwd: Path = ROOT, env: dict | None = None) -> tuple[int, str]:
    if env is None:
        # the read check is for the gate that asks for it (guarded(reads=True)),
        # never for a gate run from inside one, as ci.py's own tests do
        env = {k: v for k, v in os.environ.items() if k != "WILLOW_GUARD_READS"}
    got = subprocess.run(
        argv, cwd=cwd, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )  # fmt: skip
    print(got.stdout, end="", flush=True)
    return got.returncode, got.stdout


@functools.lru_cache(maxsize=None)  # one look per run: what's installed doesn't move
def missing_module(name: str) -> str | None:
    found = subprocess.run([PY, "-c", f"import {name}"], capture_output=True)
    return None if found.returncode == 0 else f"{name} is not installed"


def missing_tools(*names: str) -> str | None:
    gone = [n for n in names if shutil.which(n) is None]
    return f"{', '.join(gone)} not on PATH" if gone else None


def command(*argv: str, needs=None, judge=None, env: dict | None = None):
    """A gate that runs one command: unreachable when `needs` says why,
    failing on a non-zero exit or when `judge` says why. `env` is added to
    the environment it runs in."""

    def gate() -> tuple[str, str, str | None]:
        why = needs() if needs else None
        if why:
            return UNREACHABLE, "", why
        code, said = run(argv, env={**os.environ, **env} if env else None)
        if code != 0:
            return FAILING, said, f"exit {code}"
        why = judge(said) if judge else None
        return (FAILING, said, why) if why else (SATISFIED, said, None)

    gate.needs = needs or (lambda: None)
    return gate


GUARD = Path(__file__).resolve().parent / "guard"


def guarded(log: Path, reads: bool = False) -> dict:
    """The environment the add-on tests run in: the guard (guard/
    sitecustomize.py) loaded into every process they start, its breaches
    written to `log`, and no bytecode written, which is the import system's
    doing and not the add-on's. With `reads`, what they read of the repo is
    held to each add-on's reach too (reach.py), which ci-memo keys on."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (str(GUARD), env.get("PYTHONPATH", "")) if p
    )
    env["WILLOW_GUARD_LOG"] = str(log)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("WILLOW_GUARD_READS", None)
    if reads:
        env["WILLOW_GUARD_READS"] = "1"
    return env


def breaches(log: Path) -> str | None:
    """The guard's log, one line per distinct breach, or None when clean. A
    breach the add-on caught and swallowed is on it all the same."""
    if not log.is_file():
        return None
    lines = sorted(
        {steady(line) for line in log.read_text(encoding="utf-8").splitlines()}
    )
    return "; ".join(lines)[:400] if lines else None


def guarded_tests(*target: str, junit: str = "", reads: bool = False):
    """pytest over `target` under the guard: failing on a failed test, or on
    any breach of a card's promises. With WILLOW_JUNIT_DIR set (CI, on main)
    and a `junit` name, pytest's times are written there as NAME.xml, which
    times.py makes test-times.json from."""

    def gate() -> tuple[str, str, str | None]:
        why = missing_module("pytest")
        if why:
            return UNREACHABLE, "", why
        where = os.environ.get("WILLOW_JUNIT_DIR", "")
        xml = (f"--junitxml={Path(where) / junit}.xml",) if where and junit else ()
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "guard.log"
            code, said = run((*PYTEST, *target, *xml), env=guarded(log, reads))
            broke = breaches(log)
        if broke:  # first: a breach is why the tests failed, if they did
            return FAILING, said, f"broke its card's promises: {broke}"
        if code != 0:
            return FAILING, said, f"exit {code}"
        return SATISFIED, said, None

    gate.needs = lambda: missing_module("pytest")
    return gate


def port_ran(port: str):
    """compare.py skips a port it can't build and still exits 0: here that
    port's own session line must be there, every check ok."""

    def judge(said: str) -> str | None:
        if not re.search(rf"^  {port} +(\d+)/\1 session checks ok$", said, re.M):
            return f"{port}: no full session line"
        if not re.search(r"^unexplained differences: 0$", said, re.M):
            return "unexplained differences"
        return None

    return judge


def demo(name: str):
    """Make the person's files in a temporary copy, then hold them to PLANTED."""

    def gate() -> tuple[str, str, str | None]:
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp) / name
            shutil.copytree(ROOT / "demo" / name, here)
            make = str(here / "make_life.py")
            code, made = run((PY, make), cwd=here)
            if code != 0:
                return FAILING, made.replace(tmp, "<tmp>"), f"make_life.py: exit {code}"
            code, said = run((PY, make, "--check"), cwd=here)
            said = (made + said).replace(tmp, "<tmp>")  # a new folder every run
            if code != 0:
                return FAILING, said, f"make_life.py --check: exit {code}"
            return SATISFIED, said, None

    gate.needs = lambda: None  # Python alone
    return gate


def needing(needs):
    """The gate it decorates answers `needs()` with what this machine
    lacks for it, or None: what `ci.py needs` asks, with no run."""

    def put(gate):
        gate.needs = needs
        return gate

    return put


#: a record of an earlier run (main's deps record, which ci.yml downloads on a
#: pull request) whose satisfied deps verdicts a gate with the same key holds
HELD = "WILLOW_HELD_RECORD"
#: what a deps gate's run rests on beside its own folder
DEPS_RESTS_ON = ("kernel.py", "adapters/stdlib/ci/ci.py", "adapters/stdlib/ci/guard")


def deps_key(name: str, pins: str) -> str:
    """The SHA-256 of what a deps gate's run rests on: every file git tracks
    in its folder, kernel.py, ci.py and the guard, by path and bytes; which
    pins it installs; and the Python running it. The same key is the same
    run, but for what PyPI serves for a pin's own dependencies."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", f"adapters/deps/{name}", *DEPS_RESTS_ON],
        cwd=ROOT, capture_output=True, text=True,
    ).stdout  # fmt: skip
    h = hashlib.sha256()
    for rel in sorted(p for p in listed.split("\0") if p):
        path = ROOT / rel
        h.update(rel.encode() + b"\0")
        h.update((path.read_bytes() if path.is_file() else b"") + b"\0")
    h.update(f"{pins}\0{sys.version_info[0]}.{sys.version_info[1]}".encode())
    return h.hexdigest()


def held(gate: str, key: str) -> dict | None:
    """The last satisfied verdict for `gate` with this key in the record
    HELD names (a record, or a folder of them), or None: no record named, one
    that won't read or verify its chain, or no such row. Then the gate runs."""
    named = os.environ.get(HELD)
    if not named:
        return None
    path = Path(named)
    # one record, or a folder of them (main's deps job runs in shards, each
    # uploading its own): each is read and verified on its own, and one that
    # won't read holds nothing, the others still do
    records = sorted(path.rglob("record.jsonl")) if path.is_dir() else [path]
    for record in records:
        if not record.is_file():
            continue
        rows, breaks = kernel.read(record)
        if breaks:
            continue
        found = None
        for r in rows:
            if (r.get("kind") == "verdict" and r.get("who") == WHO and r.get("gate") == gate
                    and r.get("key") == key):  # fmt: skip
                found = r if r.get("state") == SATISFIED else None
        if found is not None:
            return found
    return None


def deps_add_on(name: str, pins: str = "requirements.txt"):
    """A deps add-on's tests in a fresh virtual environment of its own, with
    `pins` and pytest installed there, so one add-on's packages never decide
    whether another's tests pass. Run once at its pins and once at its floor
    (requirements-floor.txt). An install that can't be done (no network, a
    pin that won't resolve) is unreachable, not a pass, and so is a program
    its card's `programs:` names that this machine lacks, asked before
    anything is installed; only the tests' own output is hashed, never the
    installer's."""

    def needs() -> str | None:
        """A program its card's programs: names that this machine lacks;
        also what `ci.py needs` asks, so it can say so without a run."""
        lacks = missing_tools(*programs_of(name))
        return f"{lacks}, which its card's programs: names" if lacks else None

    @needing(needs)
    def gate() -> tuple[str, str, str | None]:
        here = ROOT / "adapters" / "deps" / name
        gate_name = f"deps:{name}" + ("" if pins == "requirements.txt" else "@floor")
        if os.environ.get(HELD) and held(gate_name, gate.key()) is not None:
            # the same files, pins and Python passed before: said, not rerun
            return SATISFIED, f"held: unchanged since its satisfied verdict, key {gate.key()[:12]}\n", None  # fmt: skip
        lacks = needs()
        if lacks:
            return UNREACHABLE, "", lacks
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / "env"
            got = subprocess.run(
                [PY, "-m", "venv", str(env)], capture_output=True, text=True
            )
            if got.returncode != 0:
                return UNREACHABLE, "", "couldn't make a virtual environment"
            py = str(env / ("Scripts" if os.name == "nt" else "bin") / "python")
            got = subprocess.run(
                [py, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                 "-r", str(here / pins), "pytest"],
                capture_output=True, text=True,
            )  # fmt: skip
            if got.returncode != 0:
                tail = (got.stderr or got.stdout).strip().splitlines()[-1:] or [""]
                return (
                    UNREACHABLE,
                    "",
                    f"couldn't install its requirements: {tail[0][:120]}",
                )
            log = Path(tmp) / "guard.log"
            code, said = run(
                (py, "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", str(here)),
                env=guarded(log),
            )
            said = said.replace(tmp, "<tmp>")
            broke = breaches(log)
            if broke:
                return FAILING, said, f"broke its card's promises: {broke}"
            if code != 0:
                return FAILING, said, f"exit {code}"
            return SATISFIED, said, None

    gate.online = "installs its requirements from PyPI"
    gate.key = functools.lru_cache(maxsize=None)(lambda: deps_key(name, pins))
    return gate


#: the floor rule: a dependency is also tested at its last release on or
#: before this day, or at its first release if it had none by then
FLOOR_DAY = "2021-01-01"
PYPI = "https://pypi.org/pypi/{}/json"


def pins_of(path: Path) -> dict[str, str]:
    """{package: version} from a file of `name==version` lines."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            name, version = line.split("==")
            out[name.strip().lower()] = version.strip()
    return out


def releases(package: str) -> dict[str, str]:
    """{version: first upload time} for each release with a file not yanked."""
    import json
    import urllib.request

    with urllib.request.urlopen(PYPI.format(package), timeout=30) as got:
        doc = json.load(got)
    out = {}
    for version, files in doc["releases"].items():
        times = [f["upload_time_iso_8601"] for f in files if not f.get("yanked")]
        if times:
            out[version] = min(times)
    return out


def rule_floor(uploaded: dict[str, str]) -> str:
    """The version the floor rule names, by upload time, not version order."""
    by_time = sorted(uploaded, key=uploaded.get)
    before = [v for v in by_time if uploaded[v] < FLOOR_DAY]
    return before[-1] if before else by_time[0]


def floor_line(name: str) -> str:
    card = (ROOT / "adapters" / "deps" / name / "README.md").read_text(encoding="utf-8")
    got = re.search(r"^floor: (.*)$", card.split("-->")[0], re.M)
    return got.group(1).strip() if got else ""


def programs_of(name: str) -> tuple[str, ...]:
    """The programs a deps add-on's card says it runs and PyPI doesn't
    install (`programs: tesseract`), each by its name on PATH."""
    card = (ROOT / "adapters" / "deps" / name / "README.md").read_text(encoding="utf-8")
    got = re.search(r"^programs: (.*)$", card.split("-->")[0], re.M)
    return tuple(got.group(1).replace(",", " ").split()) if got else ()


def floors() -> tuple[str, str, str | None]:
    """Each deps add-on's floor against the rule, from PyPI's upload dates: a
    floor at the rule's version passes; one above it passes only when its
    card's `floor:` line says why; one below it is fine (older than asked).
    PyPI out of reach is unreachable."""
    said, wrong = [], []
    for name in deps_add_ons():
        here = ROOT / "adapters" / "deps" / name
        for package, version in sorted(
            pins_of(here / "requirements-floor.txt").items()
        ):
            try:
                uploaded = releases(package)
            except (OSError, ValueError) as exc:
                return UNREACHABLE, "", f"couldn't read PyPI for {package}: {exc}"[:200]
            rule = rule_floor(uploaded)
            if version not in uploaded:
                wrong.append(f"{name}: {package}=={version} is not on PyPI")
                continue
            line = f"{name}: {package} floor {version}, rule {rule}"
            if uploaded[version] > uploaded[rule]:
                reason = floor_line(name).replace(f"{package} {version}", "")
                if len(reason.strip(" ;,.:")) < 20:
                    wrong.append(f"{name}: {package} {version} is above the rule's "
                                 f"{rule} and its card's floor: line gives no reason")  # fmt: skip
                    continue
                line += ", raised with a reason"
            said.append(line)
    said = "\n".join(said) + "\n"
    print(said, end="")
    if wrong:
        return FAILING, said, "; ".join(wrong)
    return SATISFIED, said, None


floors.online = "reads each pin's release history from PyPI"


def audit(path: Path) -> list[tuple[str, str, str, str]]:
    """[(package, version, advisory, first fixed or "")] that pip-audit finds
    for the pins in `path`, read as they are (--no-deps --disable-pip): the
    pins themselves, never what they would pull in. OSError when PyPI's
    advisory data is out of reach."""
    got = subprocess.run(
        [PY, "-m", "pip_audit", "-r", str(path), "--no-deps", "--disable-pip",
         "--progress-spinner", "off", "--format", "json"],
        capture_output=True, text=True,
    )  # fmt: skip
    try:
        found = json.loads(got.stdout)
    except ValueError:
        raise OSError((got.stderr.strip().splitlines() or ["no answer"])[-1]) from None
    return [
        (dep["name"], dep.get("version", ""), vuln["id"], ", ".join(vuln.get("fix_versions") or []))
        for dep in found.get("dependencies", [])
        for vuln in dep.get("vulns", [])
    ]  # fmt: skip


@needing(lambda: missing_module("pip_audit"))
def advisories() -> tuple[str, str, str | None]:
    """Each deps add-on's pins against PyPI's advisories, by pip-audit: a pin
    with one fails, since requirements.txt is what a person installs. A floor
    with one is said, not failed: requirements-floor.txt is the oldest
    version CI holds the add-on to, not one anyone is told to install, and
    raising it is a change to its card's `floor:` line, with its reason.
    PyPI out of reach is unreachable."""
    said, wrong = [], []
    for name in deps_add_ons():
        here = ROOT / "adapters" / "deps" / name
        for pins, fails in (
            ("requirements.txt", True),
            ("requirements-floor.txt", False),
        ):
            if not (here / pins).is_file():
                continue
            try:
                found = audit(here / pins)
            except OSError as exc:
                return (
                    UNREACHABLE,
                    "",
                    f"couldn't read advisories for {name}: {exc}"[:200],
                )
            if fails:
                for package, version, vuln, fixed in found:
                    line = (f"{name}: {package}=={version} in {pins} has {vuln}"
                            + (f", fixed in {fixed}" if fixed else ", no fixed release named"))  # fmt: skip
                    said.append(line)
                    wrong.append(line)
                continue
            # a floor's are counted, one line a package: an old floor can
            # have a hundred, and the line to change is its card's floor:
            for package in sorted({f[0] for f in found}):
                these = [f for f in found if f[0] == package]
                said.append(f"{name}: {package}=={these[0][1]} floor has {len(these)} "
                            f"advisor{'y' if len(these) == 1 else 'ies'}, said, not failed")  # fmt: skip
    said = "\n".join(said) + "\n" if said else "no pin has a known advisory\n"
    print(said, end="")
    if wrong:
        return FAILING, said, "; ".join(sorted(set(wrong)))[:400]
    return SATISFIED, said, None


advisories.online = "asks PyPI's advisories for each pin"


def deps_add_ons() -> list[str]:
    return sorted(
        p.name
        for p in (ROOT / "adapters" / "deps").glob("*")
        if p.is_dir() and not p.name.startswith(("_", "."))
    )


def mutant_targets() -> list[str]:
    """The stdlib add-ons mutants.py breaks: every one but itself."""
    return sorted(
        p.name
        for p in (ROOT / "adapters" / "stdlib").iterdir()
        if p.is_dir() and not p.name.startswith(("_", ".")) and p.name != "mutants"
    )


SHARDS = ROOT / "adapters" / "stdlib" / "test-shards" / "shards.py"
_reach_spec = importlib.util.spec_from_file_location(
    "willow_reach_for_ci", Path(__file__).resolve().parent / "reach.py"
)
REACH = importlib.util.module_from_spec(_reach_spec)
_reach_spec.loader.exec_module(REACH)
#: one pytest over every add-on took eight minutes, and tests:strip ran it
#: again, so each is cut into gates a job runs a few of: tests:adapters-1 to
#: -8, tests:strip-1 to -8 (--shard then spreads them over jobs); strip's
#: add-on chunks ran 820 to 900 s of test_strip's 900 once #411's tests were
#: in, so they became four, not three, and ran 810 to 904 s again by #420's,
#: so they are five; six by then, they timed out past 900 s on 3.9, 3.10
#: and 3.12 in the merge queue once #432's readers' tests were in, so eight
ADAPTER_CHUNKS = 8
STRIP_CHUNKS = 8
#: of the adapters chunks, how many hold the add-ons whose tests read past
#: their reach (reach.py: the repo's own tools, and any add-on reading docs,
#: lists or demos). The rest hold the ones that read only their reach, so a
#: change to one of those re-runs its chunk, and ci-memo stands the others.
ADAPTER_WIDE = 3


def load_shards():
    spec = importlib.util.spec_from_file_location("willow_shards_for_ci", SHARDS)
    shards = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shards)
    return shards


#: seconds each add-on test file took in one run, for cutting them by time.
#: Only the balance depends on it, never what runs: a file it doesn't list
#: counts as the median, one it lists that's gone is ignored. Made by
#: `pytest adapters/stdlib --junitxml=RUN.xml`, each testcase's time summed
#: under its file.
TIMES = Path(__file__).resolve().parent / "test-times.json"


def chunks(files: list[str], n: int, base: Path = ROOT) -> list[list[str]]:
    """`files` (paths under `base`) cut into n parts, each file in exactly
    one, by how long each took last time (TIMES), the cut test-shards makes,
    so the same files cut the same way everywhere."""
    times = json.loads(TIMES.read_text(encoding="utf-8"))
    known = sorted(times[f] for f in files if f in times)
    median = known[len(known) // 2] if known else 1.0
    return load_shards().split(
        {f: max(1, round(1000 * times.get(f, median))) for f in files}, n
    )


#: what a gate costs, in seconds on a CI runner, for the ones TIMES can't
#: price: from #353's tests (3.14) job, 2026-11-12, its four lanes at once,
#: each pytest gate's own "passed in", and alone by its lane's end less the
#: rest (tests:alone about 546 s beside tests:kernel and tests:adapters-7). A
#: gate it doesn't list weighs DEFAULT_COST. Only the balance of the shards
#: depends on these, never which gate runs.
GATE_COST = {
    "tests:alone": 550,
    "tests:docs": 90,
    "tests:kernel": 15,
    "tests:beats": 5,
    "tests:ui": 150,
    "tests:vectors": 10,
    "tests:constitution": 5,
    "tests:coverage": 5,
    "lint:check": 10,
    "lint:format": 10,
    "lint:py39": 10,
    # the deps gates that aren't a few seconds: from the queue run of #451
    # (run 48156885756), its deps job's 76 minutes by gate. forge's two are
    # the forge-play library over every card here, and 55 of them; the other
    # sixty add up to about 21 minutes, so the shards put forge's two apart
    "deps:forge": 1650,
    "deps:forge@floor": 1660,
    "deps:in-process": 200,
    "deps:wasi-python": 120,
}
DEFAULT_COST = 30
#: TIMES is written by times.py from main's own CI run (since bc34c98d), so
#: its seconds are already a runner's, taken four lanes at once as cores.py
#: runs them: a second there is a second here. (It was 0.5 when TIMES was
#: taken by hand on a busier box; kept at 0.5, it priced every adapter chunk
#: at half, and the shards put five of them in one lane.)
TIMES_TO_RUNNER = 1.0
#: a mutants gate copies the add-on, then runs its tests once per break, and
#: CI makes six breaks
MUTANT_BREAKS = 6
MUTANT_COPY = 10


def gate_weight(gate: str) -> int:
    """How long `gate` is expected to take, in whole seconds of at least one,
    for cutting gates into shards that end together. From committed data only
    (TIMES and GATE_COST), so the same gate weighs the same on every machine:
    tests:adapters-K is its chunk's test times; mutants:NAME is six runs of
    NAME's tests and a copy; a file TIMES doesn't list counts as the median,
    and a gate nothing prices as DEFAULT_COST."""
    times = json.loads(TIMES.read_text(encoding="utf-8"))
    known = sorted(times.values())
    median = known[len(known) // 2] if known else 1.0
    got = re.fullmatch(r"tests:adapters-(\d+)", gate)
    if got and 1 <= int(got.group(1)) <= ADAPTER_CHUNKS:
        part = adapter_parts()[int(got.group(1)) - 1]
        seconds = TIMES_TO_RUNNER * sum(times.get(f, median) for f in part)
    elif gate.startswith("mutants:"):
        folder = f"adapters/stdlib/{gate[len('mutants:') :]}/"
        own = [t for f, t in times.items() if f.startswith(folder)]
        seconds = MUTANT_COPY + MUTANT_BREAKS * TIMES_TO_RUNNER * (sum(own) or median)
    else:
        seconds = GATE_COST.get(gate, DEFAULT_COST)
    return max(1, round(seconds))


def adapter_parts(base: Path = ROOT) -> list[list[str]]:
    """The adapters chunks: the tests of add-ons drawn wide (reach.py) cut
    into ADAPTER_WIDE, the rest into the other chunks, each by time."""
    tests = adapter_tests(base)
    wide = {
        t for t in tests if REACH.reach(str(base), "stdlib/" + t.split("/")[2]) is None
    }
    narrow = [t for t in tests if t not in wide]
    return chunks(sorted(wide), ADAPTER_WIDE, base) + chunks(
        narrow, ADAPTER_CHUNKS - ADAPTER_WIDE, base
    )


def adapter_tests(base: Path = ROOT) -> list[str]:
    """Every add-on test file under `base`, as pytest collects them."""
    return sorted(
        p.relative_to(base).as_posix()
        for p in (base / "adapters" / "stdlib").rglob("test_*.py")
        if "__pycache__" not in p.parts
    )


LIVE = ROOT / "adapters" / "stdlib" / "ways-live" / "ways_live.py"


def live_needs() -> dict[str, tuple[str, ...]]:
    """Each of ways_live.py's checks and the programs it names, as `ways_live.py list`
    prints them ("vim  needs vim  ...")."""
    got = subprocess.run([PY, str(LIVE), "list"], capture_output=True, text=True)
    out = {}
    for line in got.stdout.splitlines():
        m = re.match(r"(\S+)\s+needs\s+(.+?)(?:\s{2,}|$)", line)
        if m:
            out[m[1]] = tuple(m[2].replace(",", " ").split())
    return out


def live_check(name: str):
    """One of ways_live.py's checks: its program run on the lines its add-on
    prints. A program that isn't installed is unreachable, never a pass."""

    def gate() -> tuple[str, str, str | None]:
        code, said = run((PY, str(LIVE), "run", name))
        said = re.sub(r"/[^ ]*/with space/", "<tmp>/", said)  # a new folder every run
        if code == kernel.ESCALATE:
            return UNREACHABLE, said, said.split(None, 3)[-1].strip()
        if code != kernel.ALIVE:
            return (
                FAILING,
                said,
                said.strip().split(None, 2)[-1][:300] or f"exit {code}",
            )
        return SATISFIED, said, None

    gate.needs = lambda: missing_tools(*live_needs().get(name, ()))
    return gate


def live_checks() -> list[str]:
    """ways_live.py's checks, by name, as `ways_live.py list` prints them."""
    got = subprocess.run([PY, str(LIVE), "list"], capture_output=True, text=True)
    return [line.split()[0] for line in got.stdout.splitlines() if line.strip()]


#: (gate, pytest target, programs it needs) for each demo whose tests CI
#: runs, written for the ones whose gate has a name of its own or needs a
#: program. A demo with tests and no row here gets one anyway, from
#: demo_tests(): a test no gate runs is a test that never fails.
DEMO_TESTS = (
    # the Craft apps taken apart and assembled: CI holds what was frozen, and
    # the tools on sources it makes, which git commits and Cargo builds
    ("demo:craft-assembly", "demo/craft-assembly", ("git", "cargo")),
    # five repositories through the stacks: the stacks, the words list and the
    # records are committed; the runs read the repositories, CI holds the rest
    ("demo:five-repos", "demo/five-repos", ()),
    # the game box: the GM's binder, a session played by code, offers at the table
    ("demo:game-box", "demo/game-box/table", ()),
    # the game box's end of the night: its handwritten page read where ocr can
    # (tesseract and its requirements), and the night held either way
    ("demo:game-box-end", "demo/game-box/end", ()),
    # the Google privacy study fetched its sources once; CI holds what it froze
    ("demo:google-privacy-2026-10-16", "demo/google-privacy-2026-10-16", ()),
    # the fleet's own known gaps asked of the code their fixes changed; the
    # runs read the fleet's repositories, CI holds only what they froze
    ("demo:known-gaps", "demo/known-gaps", ()),
    # the reusable novelty check every demo can run, over the idea pile and demos
    ("demo:novelty", "demo/test_novelty.py", ()),
    # Marisol's ofrenda: what was frozen is here, her folder made the same way
    ("demo:ofrenda-frozen", "demo/ofrenda", ()),
    # PHP2Shell's runs fetch PHP's source; CI holds only what they froze
    ("demo:php2shell", "demo/php2shell", ()),
    # a frozen recon composition over a planted target; its intel is committed
    ("demo:redteam", "demo/redteam", ()),
    # the Johnson report passed between five people's willows, with share
    ("demo:share", "demo/johnson", ()),
    # the small local models' runs, read from the box built from what's committed
    ("demo:small-models", "demo/small-models", ()),
    # Bernadette's files through every layer: readers to the trust add-ons
    ("demo:stack", "demo/bernadette", ()),
    # the Stewart crossover: its freeze, and the parts that need no network
    ("demo:stewart-crossover-frozen", "demo/stewart-crossover", ()),
    # Teodora's whole folder against the starter words list
    ("demo:teodora-words", "demo/teodora", ()),
)


def people() -> list[str]:
    return sorted(p.parent.name for p in (ROOT / "demo").glob("*/make_life.py"))


def demo_tests() -> list[tuple[str, str, tuple[str, ...]]]:
    """DEMO_TESTS, and a row for each demo whose tests no row runs: a folder
    is `demo:NAME`, or `demo:NAME-tests` beside a person's own gate; a test
    file at demo/'s top is `demo:` and its name. Written by no one."""
    rows = list(DEMO_TESTS)
    targets = [t for _, t, _ in rows]

    def run_by_none(path: Path) -> bool:
        rel = path.relative_to(ROOT).as_posix()
        return not any(rel == t or rel.startswith(t + "/") for t in targets)

    demo_dir = ROOT / "demo"
    for folder in sorted(p for p in demo_dir.iterdir() if p.is_dir()):
        tests = [p for p in folder.rglob("test_*.py") if "__pycache__" not in p.parts]
        if any(run_by_none(p) for p in tests):
            name = folder.name + ("-tests" if folder.name in people() else "")
            rows.append((f"demo:{name}", f"demo/{folder.name}", ()))
    for file in sorted(demo_dir.glob("test_*.py")):
        if run_by_none(file):
            rows.append((f"demo:{file.stem[5:]}", f"demo/{file.name}", ()))
    return rows


def gates() -> list[tuple[str, str, object]]:
    """(part, gate, how), in the one fixed order."""
    out = [
        ("lint", "lint:check", command(PY, "-m", "ruff", "check", ".",
                                       needs=lambda: missing_module("ruff"))),
        ("lint", "lint:format", command(PY, "-m", "ruff", "format", "--check", ".",
                                        needs=lambda: missing_module("ruff"))),
        # what 3.10 and later added, which ruff can't see: py39.py
        ("lint", "lint:py39", command(PY, "adapters/stdlib/ci/py39.py", "check")),
        ("tests", "tests:beats", command(PY, "kernel.py", "test")),
    ]  # fmt: skip
    pytest = lambda *target, **kw: command(  # noqa: E731
        *PYTEST, *target, needs=lambda: missing_module("pytest"), **kw
    )
    out += [
        ("tests", "tests:kernel", pytest("test_kernel.py")),
        ("tests", "tests:docs", pytest("test_docs.py", "test_docs_fires.py")),
    ]
    for k, part in enumerate(adapter_parts(), 1):
        out.append(
            (
                "tests",
                f"tests:adapters-{k}",
                guarded_tests(*part, junit=f"adapters-{k}", reads=True),
            )
        )
    # each add-on's tests again, in a copy holding only what its card uses
    out.append(("tests", "tests:alone", command(PY, "adapters/stdlib/ci/alone.py",
                needs=lambda: missing_module("pytest"))))  # fmt: skip
    out.append(
        ("tests", "tests:ui", pytest("ui"))
    )  # willow's own UI, over a scratch stack
    out.append(("tests", "tests:vectors",
                pytest("vectors/test_vectors.py", "-k", "as_it_is_now")))  # fmt: skip
    for k in range(1, STRIP_CHUNKS + 1):
        out.append(("tests", f"tests:strip-{k}", pytest(
            "test_strip.py", env={"WILLOW_STRIP_CHUNK": f"{k}/{STRIP_CHUNKS}"})))  # fmt: skip
    out.append(("tests", "tests:constitution", pytest("constitution")))
    # the coverage report, generated each run: it fails only on a clause the
    # person declared failing, and says why for each one it found nothing for
    out.append(("tests", "tests:coverage", command(PY, "constitution/coverage.py")))
    for port in PORTS:
        how = command(
            PY, "vectors/compare.py", "--port", port,
            needs=lambda p=port: missing_tools(*TOOLS[p]), judge=port_ran(port),
        )  # fmt: skip
        out.append(("ports", f"ports:{port}", how))
    # the demos A to Z, a person's folder among the rest
    demos = [("demo", f"demo:{name}", demo(name)) for name in people()]
    for gate, target, tools in demo_tests():
        demos.append(("demo", gate, command(*PYTEST, target, needs=lambda t=tools: (
            missing_module("pytest") or missing_tools(*t)))))  # fmt: skip
    out += sorted(demos, key=lambda g: g[1])
    for name in deps_add_ons():
        out.append(("deps", f"deps:{name}", deps_add_on(name)))
        out.append(("deps", f"deps:{name}@floor",
                    deps_add_on(name, "requirements-floor.txt")))  # fmt: skip
    out.append(("deps", "deps:advisories", advisories))
    out.append(("deps", "deps:floors", floors))
    for name in mutant_targets():
        how = command(PY, "adapters/stdlib/mutants/mutants.py", "run", name,
                      needs=lambda: missing_module("pytest"))  # fmt: skip
        out.append(("mutants", f"mutants:{name}", how))
    out += [("tools", f"tools:{name}", live_check(name)) for name in live_checks()]
    return out


PARTS = ("lint", "tests", "ports", "demo", "deps", "mutants", "tools")


def select(names: list[str], without: list[str], shard: str | None) -> list[str]:
    """The gates `run` runs, in GATES' order: each named one and each of a
    named part's (all of them when none is named), less the ones `without`
    names; with `shard` K/N, the Kth of N parts of those, cut by test-shards'
    own split with each gate weighing what `gate_weight` expects it to take,
    so the N parts end about together. Every gate is in exactly one of the N.
    Anything it doesn't know is refused, so a name spelled wrong never runs
    nothing."""
    every = [(part, gate) for part, gate, _ in gates()]
    known = set(PARTS) | {g for _, g in every}

    def group(name: str) -> set[str]:
        """tests:strip is its chunks, tests:strip-1 to -8, when no gate has
        that name itself."""
        if name in known:
            return {name}
        return {g for _, g in every if re.fullmatch(re.escape(name) + r"-\d+", g)}

    for name in names + without:
        if not group(name):
            raise ValueError(f"{name} isn't a part or a gate of ci.py")
    for name in without:
        if name in PARTS:
            raise ValueError(f"--without takes a gate, and {name} is a part")
    named = set().union(*map(group, names)) if names else set()
    left_out = set().union(*map(group, without)) if without else set()
    picked = [
        g
        for p, g in every
        if (not names or p in named or g in named) and g not in left_out
    ]
    if shard is None:
        return picked
    got = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)", shard)
    if not got or int(got.group(1)) > int(got.group(2)):
        raise ValueError(f"--shard {shard} isn't K/N with K from 1 to N")
    shards = load_shards()
    # each gate weighs its expected seconds, from data committed with the
    # code: the record keeps no times, and the clock would cut differently
    # on every machine
    part = shards.split({g: gate_weight(g) for g in picked}, int(got.group(2)))[
        int(got.group(1)) - 1
    ]
    return [g for g in picked if g in part]


# ── the record ───────────────────────────────────────────────────────────────
def files_sha256() -> str:
    """Every file git tracks or would track, path and bytes, hashed together:
    the tree as it is on disk, edits included."""
    names = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout.split(b"\0")
    h = hashlib.sha256()
    for name in sorted(n for n in names if n and (ROOT / n.decode()).is_file()):
        h.update(
            name + b"\0" + hashlib.sha256((ROOT / name.decode()).read_bytes()).digest()
        )
    return h.hexdigest()


def commit_time() -> str:
    got = subprocess.run(
        ["git", "log", "-1", "--format=%ct"], cwd=ROOT, capture_output=True, text=True
    )
    if got.returncode != 0 or not got.stdout.strip():
        raise SystemExit("refused: no commit to take the time from; pass --now")
    t = datetime.fromtimestamp(int(got.stdout), timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def quiet(fn, *a):
    with (
        contextlib.redirect_stdout(io.StringIO()),
        contextlib.redirect_stderr(io.StringIO()),
    ):
        return fn(*a)


def counted(path: Path) -> bool:
    """Whether `path` sits in the repo where git would track it, and so in
    `files_sha256` and in FILES.md's tree."""
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        return False
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", str(path)], cwd=ROOT, capture_output=True
    )
    return ignored.returncode != 0


def open_box(box: Path, ts: str) -> None:
    """A kernel box whose pile is this repo. Its key is made beside it; no
    seal is ever written with it. Neither may sit where git would count it:
    the record would be hashed into the files it records, and change them."""
    key = box.parent / (box.name + ".key")
    for path in (box, key):
        if counted(path):
            raise SystemExit(
                f"refused: {path} is in the repo and not ignored by git;"
                " put the record outside the repo, or under .ci-record"
            )
    if (box / "record.jsonl").exists():
        return
    if quiet(kernel.init, box, ROOT, key, ts) != kernel.ALIVE:
        raise SystemExit(f"refused: couldn't start a record at {box}")


def do_run(box: Path, chosen: list[str], ts: str) -> int:
    open_box(box, ts)
    files = files_sha256()
    python = "{}.{}".format(*sys.version_info[:2])
    states = []
    for _, gate, how in gates():
        if gate not in chosen:
            continue
        print(f"\n── {gate}", flush=True)
        state, said, why = how()
        row = {
            "gate": gate,
            "state": state,
            "files_sha256": files,
            "said_sha256": kernel.h256(steady(said)),
            "python": python,
        }
        if why:
            row["why"] = why
        if getattr(how, "key", None):  # what its run rested on, for a later run to hold
            row["key"] = how.key()
            if said.startswith("held: "):
                row["held"] = True
        skips = skipped(said)
        if skips:
            row["skipped"] = skips
        kernel.append(box, ts, "verdict", who=WHO, **row)
        states.append((gate, state, why, skips))
    print()
    for gate, state, why, skips in states:
        print(verdict_line(gate, state, why, skips))
    return code_of([s for _, s, _, _ in states])


def code_of(states: list[str]) -> int:
    if FAILING in states:
        return kernel.REFUSED
    return kernel.ESCALATE if UNREACHABLE in states or not states else kernel.ALIVE


#: what every verdict row carries, and what none may carry (a seal reader's)
VERDICT = {"gate", "state", "files_sha256", "said_sha256", "python"}
NEVER = {"proof", "subject"}


def do_verify(box: Path) -> int:
    """The kernel's verify, then: every row after the first is a well-formed
    verdict written as ci, and none is or looks like a seal."""
    code = kernel.verify(box)
    if code == kernel.REFUSED:
        return code
    rows, _ = kernel.read(box / "record.jsonl")
    bad = []
    for r in rows[1:]:
        if r["kind"] != "verdict" or r["who"] != WHO or r["standing"] != "unattested":
            bad.append(f"row {r['n']}: not a ci verdict")
        elif not VERDICT <= r.keys() or NEVER & r.keys():
            bad.append(f"row {r['n']}: not a verdict's fields")
        elif r["state"] not in (SATISFIED, FAILING, UNREACHABLE):
            bad.append(f"row {r['n']}: state {r['state']!r}")
    for b in bad:
        print(b)
    return kernel.REFUSED if bad else code


def do_show(box: Path) -> int:
    """Each gate's latest verdict."""
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ")
        return kernel.REFUSED
    latest = {r["gate"]: r for r in rows if r["kind"] == "verdict"}
    for gate, r in latest.items():
        print(
            f"{gate:<18} {r['state']:<12} python {r['python']}  row {r['n']}"
            + (f"  [{r['skipped']}]" if "skipped" in r else "")
        )
    return code_of([r["state"] for r in latest.values()])


def do_needs(names: list[str]) -> int:
    """Which of the gates named (all when none is) this machine can run, by
    what each needs, without running one."""
    picked = set(select(names, [], None))
    can, cannot, online = [], [], []
    for part, gate, how in gates():
        if gate not in picked:
            continue
        # what it needs first: a gate that installs from PyPI can still name
        # a program this machine lacks (a deps card's programs:), and then a
        # run would only say so too
        if (why := getattr(how, "needs", lambda: None)()) is not None:
            cannot.append((gate, why))
        elif getattr(how, "online", None):
            online.append((gate, how.online))
        else:
            can.append(gate)
    n = len(can) + len(cannot) + len(online)
    print(f"needs: {n} gate{'s' * (n != 1)}; {len(can)} can run here, "
          f"{len(cannot)} would be unreachable, {len(online)} known only by running")  # fmt: skip
    w = max((len(g) for g, _ in cannot), default=0)
    for gate, why in cannot:
        print(f"  {gate:<{w}}  unreachable: {why}")
    for why in sorted({y for _, y in online}):
        these = [g for g, y in online if y == why]
        print(f"  {len(these)} gate{'s' * (len(these) != 1)} ({these[0]}, ...)"
              f" only a run can tell: {why}" if len(these) > 1 else
              f"  {these[0]}  only a run can tell: {why}")  # fmt: skip
    return kernel.ESCALATE if cannot or online else kernel.ALIVE


def main(argv: list[str]) -> int:
    verb, rest = (argv[0], argv[1:]) if argv else ("", [])
    opts, args, without, it = {}, [], [], iter(rest)
    for a in it:
        if a in ("--box", "--now", "--shard"):
            opts[a] = next(it, "")
        elif a == "--without":
            without.append(next(it, ""))
        else:
            args.append(a)
    box = Path(opts.get("--box") or ROOT / ".ci-record")
    if verb == "run" and not any(a.startswith("-") for a in args + without):
        try:
            chosen = select(args, without, opts.get("--shard"))
        except ValueError as e:
            print(f"refused: {e}", file=sys.stderr)
            return kernel.REFUSED
        return do_run(box, chosen, opts.get("--now") or commit_time())
    if verb == "verify" and not args:
        return do_verify(box)
    if verb == "show" and not args:
        return do_show(box)
    if (
        verb == "needs"
        and not any(a.startswith("-") for a in args + without)
        and not opts
    ):
        try:
            return do_needs(args)
        except ValueError as e:
            print(f"refused: {e}", file=sys.stderr)
            return kernel.REFUSED
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
