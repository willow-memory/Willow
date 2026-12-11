"""suspects_trace.py: the pytest plugin suspects.py runs the tests with.
Python 3.9+.

For each test, the functions of the repository's own code it called (its
test files left out), and whether it passed. They are said once, at the
end, on one line of standard output that opens with MARK; nothing is
written. The repository is SUSPECTS_REPO in the environment.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

import pytest

MARK = "SUSPECTS-RAN "
REPO = Path(os.environ.get("SUSPECTS_REPO", ".")).resolve()
ran: dict[str, dict] = {}
_now: set = set()
# a code object's file: its path in the repo, or None
_mine: dict[str, tuple | None] = {}


def own(filename: str) -> tuple | None:
    """The repo-relative path of FILENAME when it is the repository's own
    code and not a test, else None; remembered."""
    if filename in _mine:
        return _mine[filename]
    got = None
    try:
        rel = Path(filename).resolve().relative_to(REPO)
    except (ValueError, OSError):
        rel = None
    if rel is not None and rel.suffix == ".py":
        parts = rel.parts
        test = (rel.name.startswith("test_") or rel.stem.endswith("_test")
                or rel.name == "conftest.py"
                or any(p in ("test", "tests") for p in parts[:-1]))  # fmt: skip
        if not test and not any(
            p.startswith(".") or p in ("venv", ".venv") for p in parts
        ):
            got = (rel.as_posix(),)
    _mine[filename] = got
    return got


def profile(frame, event, arg):
    if event == "call":
        code = frame.f_code
        if not code.co_name.startswith("<"):
            where = own(code.co_filename)
            if where:
                _now.add((where[0], code.co_name, code.co_firstlineno))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    _now.clear()
    threading.setprofile(profile)
    sys.setprofile(profile)
    try:
        yield
    finally:
        sys.setprofile(None)
        threading.setprofile(None)
        ran.setdefault(item.nodeid, {"failed": False, "ran": []})["ran"] = sorted(_now)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.failed:
        ran.setdefault(item.nodeid, {"failed": False, "ran": []})["failed"] = True


def pytest_unconfigure(config):
    sys.__stdout__.write("\n" + MARK + json.dumps(ran) + "\n")
    sys.__stdout__.flush()
