"""suspects.py: where a bug most likely is. The functions your failing
tests ran and your passing tests mostly didn't, ranked, before anyone reads
the code. Python 3.9+.

    python adapters/stdlib/suspects/suspects.py --repo DIR [--python PY] [--timeout S] [--most N] [--json] TEST...

It runs the tests (each TEST, a file of DIR) once with pytest, by PY (this
Python by default), with a plugin of its own that records, for each test,
which functions of the repository's own code it called; the test files are
left out. Each function is then scored the way spectrum-based fault
localization scores it, by Ochiai: the failing tests that ran it, over the
square root of all failing tests times every test that ran it. A function
every failing test runs and no passing test does scores 1.

    0.71  base64.py:422  b85encode  (2 of 2 failing tests ran it; 2 passing did)

At most N are said (5 by default), highest first; ties go to the one more
failing tests ran, then fewer passing. With `--json`, a list of {"path",
"line", "name", "score", "failed", "passed"}. The line is the function's
first, its decorators included.

It writes nothing: no file of the repository, no bytecode
(PYTHONDONTWRITEBYTECODE), no pytest cache; the plugin hands its record back
on standard output. It reads no key and goes nowhere: what it ranks is code
already on your machine, and it decides nothing.

Exit codes, the kernel's: 0 suspects ranked; 42 nothing to rank (no test
failed, or no failing test ran the repository's own code); 2 refused: a bad
command line, a TEST that isn't a file of DIR, tests that couldn't be run.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
#: the pytest plugin the tests run under, found on PYTHONPATH by its name
PLUGIN = HERE / "suspects_trace.py"
sys.path.insert(0, str(HERE.parents[2]))
import kernel  # noqa: E402

MARK = "SUSPECTS-RAN "
VALUE_OPTS = ("--repo", "--python", "--timeout", "--most")


def ochiai(failed: int, passed: int, all_failed: int) -> float:
    """How suspect a function is: 1 when every failing test and no passing
    test ran it, 0 when no failing test did."""
    if not failed or not all_failed:
        return 0.0
    return failed / math.sqrt(all_failed * (failed + passed))


def ranked(ran: dict) -> list[dict]:
    """Each function some failing test ran, scored and in order."""
    all_failed = sum(1 for t in ran.values() if t["failed"])
    count: dict[tuple, list[int]] = {}
    for t in ran.values():
        for path, name, line in t["ran"]:
            c = count.setdefault((path, line, name), [0, 0])
            c[0 if t["failed"] else 1] += 1
    out = [{"path": p, "line": ln, "name": n, "failed": f, "passed": ps,
            "score": round(ochiai(f, ps, all_failed), 4)}
           for (p, ln, n), (f, ps) in count.items() if f]  # fmt: skip
    return sorted(
        out,
        key=lambda s: (-s["score"], -s["failed"], s["passed"], s["path"], s["line"]),
    )


def record(stdout: str) -> dict | None:
    """The plugin's record, from the last line that opens with MARK."""
    for line in reversed(stdout.splitlines()):
        if line.startswith(MARK):
            try:
                got = json.loads(line[len(MARK) :])
            except ValueError:
                return None
            return got if isinstance(got, dict) else None
    return None


def traced(repo: Path, tests: list[str], python: str, timeout: int) -> dict:
    """Run TESTS in REPO under the plugin; its record. Raises ValueError."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "SUSPECTS_REPO": str(repo),
           "PYTHONPATH": os.pathsep.join(filter(None, [str(HERE), os.environ.get("PYTHONPATH")]))}  # fmt: skip
    argv = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", PLUGIN.stem,
            "--tb=no", *tests]  # fmt: skip
    try:
        got = subprocess.run(argv, cwd=repo, env=env, stdin=subprocess.PIPE, capture_output=True,
                             text=True, timeout=timeout, check=False)  # fmt: skip
    except subprocess.TimeoutExpired as e:
        raise ValueError(f"the tests took more than {timeout}s") from e
    except OSError as e:
        raise ValueError(f"{python} can't be run ({e.__class__.__name__})") from e
    rec = record(got.stdout)
    if rec is None:
        last = (got.stderr.strip() or got.stdout.strip()).splitlines()[-1:] or [
            "nothing said"
        ]
        raise ValueError(f"the tests couldn't be run with the plugin: {last[0][:200]}")
    return rec


def said(s: dict, all_failed: int) -> str:
    return (f"{s['score']:.2f}  {s['path']}:{s['line']}  {s['name']}  "
            f"({s['failed']} of {all_failed} failing test{'' if all_failed == 1 else 's'} "
            f"ran it; {s['passed']} passing did)")  # fmt: skip


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def usage() -> int:
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    o: dict = {}
    tests: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_OPTS and i + 1 < len(argv) and a not in o:
            o[a] = argv[i + 1]
            i += 2
        elif a == "--json" and a not in o:
            o[a] = True
            i += 1
        elif a.startswith("--"):
            return usage()
        else:
            tests.append(a)
            i += 1
    if "--repo" not in o or not tests:
        return usage()
    for k in ("--timeout", "--most"):
        if k in o and (not o[k].isdigit() or int(o[k]) < 1):
            return usage()
    repo = Path(o["--repo"]).resolve()
    if not repo.is_dir():
        return refuse(f"{repo} is not a folder")
    for t in tests:
        p = (repo / t).resolve()
        if not p.is_file() or repo not in p.parents:
            return refuse(f"{t} is not a file of {repo}")
    try:
        ran = traced(
            repo,
            tests,
            o.get("--python", sys.executable),
            int(o.get("--timeout", "300")),
        )
    except ValueError as e:
        return refuse(str(e))
    all_failed = sum(1 for t in ran.values() if t["failed"])
    top = ranked(ran)[: int(o.get("--most", "5"))]
    if "--json" in o:
        print(json.dumps(top))
    elif not all_failed:
        print(f"no test failed: {len(ran)} ran")
    elif not top:
        print(f"{all_failed} test{'' if all_failed == 1 else 's'} failed, "
              "and none ran a function of the repository's own code")  # fmt: skip
    else:
        for s in top:
            print(said(s, all_failed))
    return kernel.ALIVE if top else kernel.ESCALATE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
