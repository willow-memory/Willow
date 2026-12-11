"""hook_checks.py: after an edit, the edited file compiled and the tests that
reach it run, and only what failed handed back, the same for the same file.
Python 3.9+.

    python adapters/stdlib/hook-checks/hook_checks.py run [--repo DIR] [--python PY] [--timeout S]
    python adapters/stdlib/hook-checks/hook_checks.py check [--repo DIR] [--python PY] [--timeout S]
        [--first TEST ...] FILE...

`run` is a PostToolUse hook. It reads what the assistant just did (the JSON
Claude Code, Gemini CLI and Cursor send on standard input). After a Write,
Edit or MultiEdit of a file in the repository (DIR, else the call's `cwd`,
else here):

    compiled  a .py file by Python's own compile(), a .json file by the json
              module, a .toml file by tomllib (Python 3.11 and later): where
              it doesn't, the line, and no test is run
    tested    the test files that reach it, by name and by import: a
              test_NAME.py or NAME_test.py, or one whose import lines name
              its module; a test file edited is its own. pytest runs them,
              under PY (this Python by default), in the repository, with no
              bytecode and no cache written

What comes back is the check's sentence and, when something failed, only
the failures: pytest's FAILURES and ERRORS, with the repository's path and
the run's timing taken out, so the same file gives the same words. It is
printed as the JSON a PostToolUse hook prints, with the words as its
`additionalContext`, and, when something failed, as a `block` decision's
`reason`, which Claude Code hands the assistant. The edit is already made: a
PostToolUse hook can only say what it did. Any other call, and a file with
nothing to check, print nothing.

    src/net.py compiles; 1 test file reaches it (tests/test_net.py), and failed:
    ___________ test_retry_limit ___________
    tests/test_net.py:7: in test_retry_limit
        assert net.RETRY_LIMIT == 5
    E   assert 3 == 5
    FAILED tests/test_net.py::test_retry_limit - assert 3 == 5

`check` is the same for a person: each FILE checked, its words printed.

It reads the repository's files and runs its tests; it writes nothing of its
own and never reads the key. Exit codes: 0 allowed (or `check` found nothing
failing); 42 `check` found a failure; 2 refused (a bad command line, a call
it can't read, DIR not a folder).
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = (
    "usage: hook_checks.py run [--repo DIR] [--python PY] [--timeout S]\n"
    "       hook_checks.py check [--repo DIR] [--python PY] [--timeout S] [--first TEST ...] FILE..."
)
EDITS = ("Write", "Edit", "MultiEdit")
#: folders never looked in for tests
SKIP = {".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules", "__pycache__",
        ".tox", ".nox", "build", "dist", "site-packages", ".mypy_cache", ".pytest_cache"}  # fmt: skip
#: the most test files run for one edit
FILES = 20
#: the most lines of failures handed back
LINES = 80
TIMEOUT = 120


def options(argv: list[str]) -> tuple[dict, list[str]] | None:
    o, rest, it = {}, [], iter(argv)
    for a in it:
        if a == "--first":
            v = next(it, None)
            if not v or "::" not in v:
                return None
            o.setdefault(a, []).append(v)
        elif a in ("--repo", "--python", "--timeout"):
            v = next(it, None)
            if v is None or a in o or not v:
                return None
            o[a] = v
        elif a.startswith("--"):
            return None
        else:
            rest.append(a)
    t = o.get("--timeout", str(TIMEOUT))
    if not t.isdigit() or int(t) < 1:
        return None
    return o, rest


def inside(repo: Path, path: str) -> Path | None:
    p = Path(path)
    p = (p if p.is_absolute() else repo / p).resolve()
    try:
        p.relative_to(repo)
    except ValueError:
        return None
    return p


def compiled(path: Path, rel: str) -> str | None:
    """Why the file doesn't compile; "" when it does; None for a kind with
    no compiler here."""
    kind = path.suffix.lower()
    if kind not in (".py", ".json", ".toml"):
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as e:
        return f"{rel}: not UTF-8 at byte {e.start}"
    if kind == ".py":
        try:
            compile(text, rel, "exec", dont_inherit=True)
        except SyntaxError as e:
            line = (e.text or "").rstrip("\n")
            return f"{rel}:{e.lineno}: {e.msg}" + (
                f"\n    {line.strip()}" if line.strip() else ""
            )
        except ValueError as e:  # a null byte
            return f"{rel}: {e}"
        return ""
    if kind == ".json":
        try:
            json.loads(text)
        except ValueError as e:
            return f"{rel}:{getattr(e, 'lineno', '?')}: {getattr(e, 'msg', e)}"
        return ""
    try:
        import tomllib
    except ImportError:
        return None
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return f"{rel}: {e}"
    return ""


def is_test(path: Path) -> bool:
    return path.suffix == ".py" and (
        path.name.startswith("test_") or path.stem.endswith("_test")
    )


def test_files(repo: Path) -> list[Path]:
    out = []
    for d, dirs, names in os.walk(repo):
        dirs[:] = sorted(
            x for x in dirs if x not in SKIP and not x.endswith(".egg-info")
        )
        out += [Path(d) / n for n in sorted(names) if is_test(Path(n))]
    return out


def module_of(path: Path) -> str:
    return path.parent.name if path.name == "__init__.py" else path.stem


def reaching(repo: Path, path: Path) -> list[Path]:
    """The test files that reach PATH: itself when it is one; else by name,
    then by an import line that names its module."""
    if path.suffix != ".py":
        return []
    if is_test(path):
        return [path]
    m = re.escape(module_of(path))
    imports = re.compile(
        rf"^\s*(?:from\s+(?:[\w.]*\.)?{m}(?:\.[\w.]*)?\s+import\b"
        rf"|import\s+(?:[\w.]+\s*,\s*)*(?:[\w.]*\.)?{m}\b(?!\.?\w))",
        re.M,
    )
    named = {f"test_{module_of(path)}.py", f"{module_of(path)}_test.py"}
    out = []
    for f in test_files(repo):
        if f.name in named:
            out.append(f)
            continue
        try:
            if imports.search(f.read_text(encoding="utf-8", errors="replace")):
                out.append(f)
        except OSError:
            continue
    return out


def failures(out: str) -> str:
    """pytest's FAILURES and ERRORS sections and its summary lines, nothing
    else: no timing, no header."""
    lines = out.splitlines()
    keep, on = [], False
    for s in lines:
        bar = re.match(r"^=+ (.+?) =+$", s)
        if bar:
            on = bar.group(1) in ("FAILURES", "ERRORS")
            continue
        if on or re.match(r"^(FAILED|ERROR) ", s):
            keep.append(s)
    if not keep:  # a run that failed in a way pytest didn't section
        keep = [s for s in lines if s.strip()][-LINES:]
    if len(keep) > LINES:  # cut the tracebacks, never the names of what failed
        named = [s for s in keep if re.match(r"^(FAILED|ERROR) ", s)]
        rest = [s for s in keep if not re.match(r"^(FAILED|ERROR) ", s)]
        room = max(LINES - len(named), 0)
        keep = rest[:room] + [f"[{len(rest) - room} more lines not shown]"] + named
    return "\n".join(keep)


def tested(
    repo: Path, files: list[Path], python: str, timeout: int, ids: tuple = ()
) -> tuple[bool, str]:
    """(passed, what to say): pytest on FILES in REPO, writing nothing; or,
    given IDS, on those tests alone. IDS pytest can't find pass, unsaid:
    the files are run next."""
    rels = list(ids) or [str(f.relative_to(repo)) for f in files]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    argv = [
        python,
        "-m",
        "pytest",
        "-q",
        "--tb=short",
        "-p",
        "no:cacheprovider",
        "--",
        *rels,
    ]
    try:
        proc = subprocess.Popen(argv, cwd=repo, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                errors="replace", start_new_session=True)  # fmt: skip
    except OSError as e:
        return False, f"{python} didn't start: {e.strerror}"
    try:
        # an empty pipe, not /dev/null: opening that is a write
        out, _ = proc.communicate(input="", timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        else:
            proc.kill()
        proc.communicate()
        return False, f"the tests ran past {timeout} seconds and were stopped"
    out = out.replace(str(repo) + os.sep, "")
    if "No module named pytest" in out:
        return False, f"pytest isn't installed for {python}, so no test was run"
    if proc.returncode == 0:
        last = [s for s in out.splitlines() if s.strip()][-1:] or ["passed"]
        return True, re.sub(r"\s+in [\d.]+s.*$", "", last[0].strip("= "))
    if ids and proc.returncode == 4:  # a test of IDS not found
        return True, ""
    if proc.returncode == 5:
        return True, "no test was collected"
    return False, failures(out)


def checked(
    repo: Path, path: Path, python: str, timeout: int, first: tuple = ()
) -> tuple[bool, str]:
    """(passed, the words); "" for a file with nothing to check. FIRST, tests
    of the files that reach it, run first: when one fails, the rest aren't."""
    rel = path.relative_to(repo).as_posix()
    if not path.is_file():
        return True, ""
    why = compiled(path, rel)
    if why:
        return False, f"{rel} doesn't compile, so no test was run:\n{why}"
    files = reaching(repo, path)
    said = f"{rel} compiles" if why == "" else ""
    if not files:
        if not said:
            return True, ""
        tail = "; no test file imports it" if path.suffix == ".py" else ""
        return True, f"{said}{tail}."
    more = f", the first {FILES} of {len(files)}" if len(files) > FILES else ""
    reach = {f.relative_to(repo).as_posix() for f in files}
    files = files[:FILES]
    names = ", ".join(f.relative_to(repo).as_posix() for f in files)
    n = f"{len(files)} test file{'' if len(files) == 1 else 's'} reach{'es' if len(files) == 1 else ''} it"
    head = f"{said}; {n}" if said else n[0].upper() + n[1:]
    ids = tuple(i for i in first if i.split("::")[0] in reach)
    if ids:
        ok, what = tested(repo, files, python, timeout, ids)
        if not ok:
            return False, f"{head} ({names}{more}), and failed:\n{what}"
    ok, what = tested(repo, files, python, timeout)
    if ok:
        return True, f"{head} ({names}{more}): {what}."
    return False, f"{head} ({names}{more}), and failed:\n{what}"


def main(argv: list[str]) -> int:
    got = options(argv[1:]) if argv[:1] in (["run"], ["check"]) else None
    if (
        got is None
        or (argv[0] == "run") == bool(got[1])
        or (argv[0] == "run" and "--first" in got[0])
    ):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    o, files = got
    python, timeout = (
        o.get("--python", sys.executable),
        int(o.get("--timeout", TIMEOUT)),
    )
    if argv[0] == "check":
        repo = Path(o.get("--repo", ".")).resolve()
        if not repo.is_dir():
            print(f"refused: {repo} is not a folder", file=sys.stderr)
            return kernel.REFUSED
        bad = False
        for f in files:
            p = inside(repo, f)
            if p is None:
                print(f"{f}: not in {repo}")
                continue
            ok, said = checked(repo, p, python, timeout, tuple(o.get("--first", ())))
            print(said or f"{p.relative_to(repo).as_posix()}: nothing to check.")
            bad = bad or not ok
        return kernel.ESCALATE if bad else kernel.ALIVE
    try:
        call = json.loads(sys.stdin.read())
    except ValueError:
        call = None
    if not isinstance(call, dict):
        print(
            "refused: the call isn't a JSON object, so it can't be checked",
            file=sys.stderr,
        )
        return kernel.REFUSED
    given = call.get("tool_input")
    target = given.get("file_path") if isinstance(given, dict) else None
    if call.get("tool_name") not in EDITS or not isinstance(target, str) or not target:
        return kernel.ALIVE
    cwd = call.get("cwd")
    repo = Path(
        o.get("--repo") or (cwd if isinstance(cwd, str) and cwd else ".")
    ).resolve()
    if not repo.is_dir():
        print(f"refused: {repo} is not a folder", file=sys.stderr)
        return kernel.REFUSED
    p = inside(repo, target)
    if p is None:
        return kernel.ALIVE
    ok, said = checked(repo, p, python, timeout)
    if not said:
        return kernel.ALIVE
    out: dict = {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": said,
        }
    }
    if not ok:
        out = {"decision": "block", "reason": said, **out}
    print(json.dumps(out, ensure_ascii=False))
    return kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
