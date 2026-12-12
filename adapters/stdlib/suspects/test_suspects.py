"""suspects: the function the failing tests ran and the passing ones didn't
comes first; nothing written; and what it refuses."""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "suspects.py"
spec = importlib.util.spec_from_file_location("suspects", SCRIPT)
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)

SHOP = """def price(n):
    return n * 3


def total(items):
    return sum(price(n) for n in items)


def label(n):
    return f"{n} items"
"""
TESTS = """from shop import label, price, total


def test_price():
    assert price(2) == 4


def test_total():
    assert total([1, 2]) == 6


def test_label():
    assert label(2) == "2 items"
"""


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, argv)],
                          capture_output=True, text=True)  # fmt: skip


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    (r / "tests").mkdir(parents=True)
    (r / "shop.py").write_text(SHOP)
    (r / "tests" / "conftest.py").write_text(
        "import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n"
    )
    (r / "tests" / "test_shop.py").write_text(TESTS)
    return r


def test_the_function_every_failing_test_ran_comes_first(repo):
    got = run("--repo", repo, "--json", "tests/test_shop.py")
    assert got.returncode == 0, got.stderr
    top = json.loads(got.stdout)
    assert top[0] == {"path": "shop.py", "line": 1, "name": "price", "failed": 2,
                      "passed": 0, "score": 1.0}  # fmt: skip
    assert [s["name"] for s in top] == ["price", "total"], (
        "label ran only in a passing test"
    )
    assert top[1]["score"] == round(1 / math.sqrt(2), 4)


def test_the_words(repo):
    got = run("--repo", repo, "tests/test_shop.py")
    assert got.stdout.splitlines()[0] == (
        "1.00  shop.py:1  price  (2 of 2 failing tests ran it; 0 passing did)"
    )


def test_it_writes_nothing(repo):
    before = sorted(p.relative_to(repo) for p in repo.rglob("*"))
    run("--repo", repo, "tests/test_shop.py")
    assert sorted(p.relative_to(repo) for p in repo.rglob("*")) == before


def test_most(repo):
    got = run("--repo", repo, "--most", "1", "--json", "tests/test_shop.py")
    assert [s["name"] for s in json.loads(got.stdout)] == ["price"]


def test_no_test_failed(repo):
    (repo / "shop.py").write_text(SHOP.replace("n * 3", "n * 2"))
    got = run("--repo", repo, "tests/test_shop.py")
    assert got.returncode == 42 and got.stdout == "no test failed: 3 ran\n"


def test_a_failing_test_that_ran_none_of_the_code(repo):
    (repo / "shop.py").write_text(SHOP.replace("n * 3", "n * 2"))
    (repo / "tests" / "test_other.py").write_text("def test_x():\n    assert 1 == 2\n")
    got = run("--repo", repo, "tests/test_other.py")
    assert got.returncode == 42
    assert (
        "1 test failed, and none ran a function of the repository's own code"
        in got.stdout
    )


def test_ties_go_to_more_failing_then_fewer_passing():
    ran = {
        "a": {"failed": True, "ran": [["m.py", "f", 1], ["m.py", "g", 5]]},
        "b": {"failed": True, "ran": [["m.py", "f", 1]]},
        "c": {"failed": False, "ran": [["m.py", "g", 5], ["m.py", "h", 9]]},
    }
    top = sp.ranked(ran)
    assert [s["name"] for s in top] == ["f", "g"], "h ran in no failing test"
    assert top[0]["score"] == 1.0 and top[1]["score"] == round(1 / math.sqrt(2 * 2), 4)
    even = {"a": {"failed": True, "ran": [["m.py", "z", 1], ["m.py", "y", 2]]}}
    assert [s["name"] for s in sp.ranked(even)] == ["z", "y"], "then by place"


def test_ochiai_at_its_edges():
    assert sp.ochiai(0, 3, 2) == 0.0
    assert sp.ochiai(1, 0, 0) == 0.0
    assert sp.ochiai(2, 0, 2) == 1.0


def test_the_record_is_the_last_marked_line():
    out = 'noise\nSUSPECTS-RAN {"a": 1}\nmore\nSUSPECTS-RAN {"b": 2}\n'
    assert sp.record(out) == {"b": 2}
    assert sp.record("SUSPECTS-RAN [1]\n") is None
    assert sp.record("SUSPECTS-RAN {bad\n") is None
    assert sp.record("nothing\n") is None


@pytest.mark.parametrize("argv", [
    [],
    ["--repo", "x"],
    ["--repo", "x", "--most", "0", "t.py"],
    ["--repo", "x", "--timeout", "soon", "t.py"],
    ["--repo", "x", "--color", "t.py"],
    ["--repo", "x", "--repo", "y", "t.py"],
])  # fmt: skip
def test_what_the_command_line_refuses(argv):
    got = run(*argv)
    assert got.returncode == 2 and "suspects.py" in got.stderr


def test_a_test_outside_the_repo_is_refused(repo, tmp_path):
    (tmp_path / "test_out.py").write_text("def test_x():\n    pass\n")
    got = run("--repo", repo, "../test_out.py")
    assert got.returncode == 2 and "is not a file of" in got.stderr


def test_a_repo_that_isn_t_a_folder(tmp_path):
    got = run("--repo", tmp_path / "nowhere", "t.py")
    assert got.returncode == 2 and "is not a folder" in got.stderr


def test_a_python_that_can_t_run_the_plugin(repo):
    got = run("--repo", repo, "--python", repo / "shop.py", "tests/test_shop.py")
    assert got.returncode == 2 and "can't be run" in got.stderr
    got = run("--repo", repo, "--python", "/bin/true", "tests/test_shop.py")
    assert got.returncode == 2 and "couldn't be run with the plugin" in got.stderr


def test_too_slow_is_refused(repo):
    (repo / "tests" / "test_slow.py").write_text(
        "import time\n\n\ndef test_slow():\n    time.sleep(5)\n"
    )
    got = run("--repo", repo, "--timeout", "1", "tests/test_slow.py")
    assert got.returncode == 2 and "more than 1s" in got.stderr
